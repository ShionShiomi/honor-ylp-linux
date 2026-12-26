// SPDX-License-Identifier: GPL-2.0-only
// One explicitly requested RAW burst. No service, auto-open or flash control.
#include <libcamera/libcamera.h>
#include <libcamera/formats.h>
#include <linux/dma-buf.h>
#include <linux/videodev2.h>
#include <fcntl.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <mutex>
#include <set>
#include <stdexcept>
#include <utility>

using namespace libcamera;
using namespace std::chrono_literals;
namespace fs = std::filesystem;
static volatile sig_atomic_t cancelled;
static void cancel(int) { cancelled = 1; }

static void check(bool ok, const char *what)
{
	if (!ok)
		throw std::runtime_error(what);
}

// Write privately in the destination directory. Publish only after the
// stream has stopped, without replacing a file that appeared meanwhile.
struct RawOutput {
	const fs::path target;
	std::string temporary;
	int fd = -1;

	explicit RawOutput(const fs::path &path)
		: target(path), temporary((path.parent_path() / ".ylp-raw-XXXXXX").string())
	{
		struct stat st;
		check(lstat(path.c_str(), &st) < 0 && errno == ENOENT,
		      "need a new RAW output path");
		fd = mkostemp(temporary.data(), O_CLOEXEC);
		check(fd >= 0, "cannot create a temporary RAW file");
	}

	RawOutput(const RawOutput &) = delete;
	RawOutput &operator=(const RawOutput &) = delete;

	~RawOutput()
	{
		if (fd >= 0)
			close(fd);
		if (!temporary.empty() && unlink(temporary.c_str()))
			std::cerr << "could not remove " << temporary << "\n";
	}

	bool writeAll(const uint8_t *data, size_t count)
	{
		while (count && !cancelled) {
			ssize_t n = write(fd, data, count);
			if (n < 0 && errno == EINTR)
				continue;
			if (n <= 0)
				return false;
			data += n;
			count -= n;
		}
		return count == 0;
	}

	void publish()
	{
		check(!fdatasync(fd), "output sync failed");
		check(!close(std::exchange(fd, -1)), "output close failed");
		check(!cancelled, "capture cancelled");
		check(!renameat2(AT_FDCWD, temporary.c_str(), AT_FDCWD, target.c_str(),
				 RENAME_NOREPLACE), "could not publish new RAW file");
		temporary.clear();
	}
};

static bool validLayout(const StreamConfiguration &cfg, Size size, PixelFormat format)
{
	const unsigned int stride = (size.width * 5 / 4 + 15) & ~15U;
	return cfg.size == size && cfg.pixelFormat == format && cfg.stride == stride &&
	       cfg.frameSize == stride * size.height;
}

// Compare the same Bayer site two pixels apart, skipping the fifth RAW10
// byte and row padding. Normalise by intensity to reduce sensitivity to AE.
static double contrast(const uint8_t *pixels, unsigned w, unsigned h, unsigned stride)
{
	uint64_t sum = 0, energy = 0;
	for (unsigned y = h / 3; y < h * 2 / 3; y += 2) {
		const auto *row = pixels + y * stride;
		for (unsigned x = w / 12; x < w / 6; ++x) {
			const auto *group = row + 5 * x;
			for (int c = 0; c < 2; ++c) {
				int d = group[c] - group[c + 2];
				energy += d * d;
				sum += group[c] * group[c] + group[c + 2] * group[c + 2];
			}
		}
	}
	return double(energy) / std::max<uint64_t>(1, sum);
}

struct Lens {
	int fd = -1;
	v4l2_queryctrl range{};
	~Lens() { if (fd >= 0) close(fd); }

	void openMain()
	{
		fs::path node;
		for (const auto &entry : fs::directory_iterator("/sys/class/video4linux")) {
			std::string name;
			std::getline(std::ifstream(entry.path() / "name"), name);
			if (name.starts_with("gt9772 ") && name.ends_with("-000c")) {
				check(node.empty(), "ambiguous lens");
				node = fs::path("/dev") / entry.path().filename();
			}
		}
		check(!node.empty(), "no calibrated GT9772 subdev");
		fd = open(node.c_str(), O_RDWR | O_CLOEXEC);
		range.id = V4L2_CID_FOCUS_ABSOLUTE;
		check(fd >= 0 && !ioctl(fd, VIDIOC_QUERYCTRL, &range) &&
		      range.minimum > 0 && range.minimum < range.maximum &&
		      range.maximum <= 1023 && range.step == 1, "invalid focus range");
	}

	void move(int position)
	{
		check(!cancelled && position >= range.minimum && position <= range.maximum,
		      "cancelled or outside calibrated travel");
		v4l2_control ctrl{ V4L2_CID_FOCUS_ABSOLUTE, position };
		check(!ioctl(fd, VIDIOC_S_CTRL, &ctrl), "focus command failed");
	}
};

struct Capture {
	std::shared_ptr<Camera> cam;
	std::unique_ptr<CameraConfiguration> config;
	std::unique_ptr<FrameBufferAllocator> pool;
	std::vector<std::unique_ptr<Request>> requests;
	std::deque<Request *> completed;
	std::mutex lock;
	std::condition_variable changed;
	bool acquired = false, started = false;
	uint64_t lastTime = 0;
	unsigned lastSeq = 0;

	void done(Request *req)
	{
		std::lock_guard guard(lock);
		completed.push_back(req);
		changed.notify_one();
	}

	void start(CameraManager &manager, const std::string &model)
	{
		for (auto &c : manager.cameras()) {
			if (c->properties().get(properties::Model) == model) {
				check(!cam, "ambiguous sensor");
				cam = c;
			}
		}
		check(cam && !cam->acquire(), "camera missing or busy");
		acquired = true;
		config = cam->generateConfiguration({ StreamRole::Raw });
		check(config && config->size() == 1, "no RAW route");
		auto &cfg = config->at(0);
		const Size size = model == "ov13b10" ? Size(4208, 3120) :
				  model == "ov08x40" ? Size(1920, 1200) : Size(1600, 1200);
		cfg.size = size;
		// Both generations use identical packed bytes. Negotiate the
		// actual kernel fourcc and report the measured mosaic separately.
		const auto available = cfg.formats().pixelformats();
		const auto legacy = model == "sc202cs" ? formats::SRGGB10_CSI2P
						      : formats::SGRBG10_CSI2P;
		const auto bggr = formats::SBGGR10_CSI2P;
		const auto fmt = std::find(available.begin(), available.end(), bggr) != available.end()
					 ? bggr : legacy;
		check(std::find(available.begin(), available.end(), fmt) != available.end(),
		      "unexpected RAW format");
		cfg.pixelFormat = fmt;
		check(config->validate() != CameraConfiguration::Invalid &&
		      validLayout(cfg, size, fmt), "unsupported RAW layout");
		check(!cam->configure(config.get()) && validLayout(cfg, size, fmt),
		      "unexpected configured RAW layout");
		std::cout << model << " " << cfg.toString() << " stride=" << cfg.stride << " mosaic=BGGR\n";
		pool = std::make_unique<FrameBufferAllocator>(cam);
		check(pool->allocate(cfg.stream()) >= 3, "need three RAW buffers");
		for (const auto &buf : pool->buffers(cfg.stream())) {
			auto req = cam->createRequest(requests.size());
			check(req && !req->addBuffer(cfg.stream(), buf.get()), "request setup failed");
			requests.push_back(std::move(req));
		}
		cam->requestCompleted.connect(this, &Capture::done);
		check(!cam->start(), "start failed");
		started = true;
		for (auto &req : requests)
			check(!cam->queueRequest(req.get()), "queue failed");
	}

	~Capture()
	{
		if (started)
			cam->stop();
		if (acquired) {
			cam->requestCompleted.disconnect(this);
			requests.clear();
			pool.reset();
			cam->release();
		}
	}

	enum class Use { Measure, Discard, Save };

	double frame(Use use, RawOutput *output = nullptr,
		     std::set<uint64_t> *buffers = nullptr)
	{
		std::unique_lock guard(lock);
		check(changed.wait_for(guard, 3s, [&] { return !completed.empty(); }),
		      "frame timeout");
		auto *req = completed.front();
		completed.pop_front();
		guard.unlock();
		check(!cancelled && req->status() == Request::RequestComplete, "capture cancelled");
		if (buffers)
			buffers->insert(req->cookie());
		auto &cfg = config->at(0);
		auto *buf = req->findBuffer(cfg.stream());
		check(buf && buf->planes().size() == 1, "missing RAW plane");
		const auto &meta = buf->metadata();
		check(meta.status == FrameMetadata::FrameSuccess && meta.planes().size() == 1 &&
		      meta.planes()[0].bytesused == cfg.frameSize && meta.timestamp > lastTime &&
		      (!lastTime || meta.sequence == lastSeq + 1), "invalid frame metadata or gap");
		lastTime = meta.timestamp;
		lastSeq = meta.sequence;
		auto plane = buf->planes()[0];
		check(plane.offset == 0 && plane.length >= cfg.frameSize, "unexpected plane");
		double score = 0;
		if (use != Use::Discard) {
			int fd = plane.fd.get();
			void *data = mmap(nullptr, cfg.frameSize, PROT_READ, MAP_SHARED, fd, 0);
			check(data != MAP_FAILED, "RAW mapping failed");
			dma_buf_sync sync{ DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ };
			bool ok = !ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync);
			if (ok) {
				auto *pixels = static_cast<const uint8_t *>(data);
				if (use == Use::Measure)
					score = contrast(pixels, cfg.size.width, cfg.size.height, cfg.stride);
				else
					ok = output && output->writeAll(pixels, cfg.frameSize);
				sync.flags = DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ;
				ok = !ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync) && ok;
			}
			int ret = munmap(data, cfg.frameSize);
			check(!ret && ok && !cancelled, "RAW sync, write or unmap failed");
			std::cout << "seq=" << lastSeq << " ns=" << lastTime
				  << " bytes=" << cfg.frameSize << " buffer=" << req->cookie();
			if (use == Use::Measure)
				std::cout << " contrast=" << score;
			std::cout << "\n";
		}
		if (use != Use::Save) {
			req->reuse(Request::ReuseBuffers);
			check(!cam->queueRequest(req), "requeue failed");
		}
		return score;
	}
};

template<class Sample>
static int autofocus(int lo, int hi, Sample sample)
{
	double peak = -1, floor = 2;
	int best = lo;
	std::set<int> seen;
	auto measure = [&](int p) {
		if (p < lo || p > hi || !seen.insert(p).second)
			return;
		double score = sample(p);
		floor = std::min(floor, score);
		if (score > peak) {
			peak = score;
			best = p;
		}
	};
	for (int i = 0; i <= 6; ++i)
		measure(lo + (hi - lo) * i / 6);
	const int centre = best;
	for (int i : { -1, 1 })
		measure(centre + i * std::max(1, (hi - lo) / 12));
	check(peak > floor, "no contrast variation");
	return best;
}

static void testOutput()
{
	std::string dir = (fs::temp_directory_path() / "ylp-camera-test-XXXXXX").string();
	check(mkdtemp(dir.data()), "test directory");
	const fs::path target = fs::path(dir) / "frame.raw";
	const uint8_t data[] = { 0x31, 0x23, 0x55, 0x2a, 0xff };
	{
		RawOutput partial(target);
		check(partial.writeAll(data, 1), "partial write");
	}
	check(fs::is_empty(dir), "partial RAW left behind");
	{
		RawOutput first(target), second(target);
		check(first.writeAll(data, sizeof(data)) && !fs::exists(target), "premature publish");
		first.publish();
		bool rejected = false;
		try {
			second.publish();
		} catch (const std::runtime_error &) {
			rejected = true;
		}
		check(rejected && fs::file_size(target) == sizeof(data), "overwrote RAW output");
	}
	check(fs::remove(target) && fs::remove(dir), "test cleanup");
}

int main(int argc, char **argv) try
{
	if (argc == 2 && std::string(argv[1]) == "--self-test") {
		testOutput();
		StreamConfiguration cfg;
		cfg.pixelFormat = formats::SGRBG10_CSI2P;
		cfg.size = Size(4208, 3120);
		cfg.stride = 5264;
		cfg.frameSize = 16423680;
		check(validLayout(cfg, cfg.size, cfg.pixelFormat), "packed RAW10 layout");
		check(!validLayout(cfg, cfg.size, formats::SRGGB10_CSI2P), "wrong Bayer order");
		cfg.stride = 5260;
		check(!validLayout(cfg, cfg.size, cfg.pixelFormat), "missing stride padding");
		std::vector<uint8_t> row(5264 * 6);
		check(contrast(row.data(), 4208, 6, 5264) == 0, "flat field");
		for (unsigned i = 0; i < 5260; i += 5)
			row[5264 * 2 + i] = 128;
		check(contrast(row.data(), 4208, 6, 5264) > 0, "edge detection");
		check(autofocus(50, 650, [](int p) { return 1.0 / (1 + abs(p - 400)); }) == 400,
		      "peak selection");
		return 0;
	}
	check(argc == 3 || argc == 4, "usage: ylp-camera MODEL NEW.raw [--focus]");
	const std::string model(argv[1]);
	check(model == "ov08x40" || model == "ov13b10" || model == "sc202cs", "unknown model");
	check(argc == 3 || (model == "ov13b10" && std::string(argv[3]) == "--focus"),
	      "focus is only available on the calibrated main module");
	signal(SIGINT, cancel);
	signal(SIGTERM, cancel);
	RawOutput output(argv[2]);
	CameraManager manager;
	check(!manager.start(), "libcamera unavailable");
	Lens lens;
	Capture capture;
	capture.start(manager, model);
	std::set<uint64_t> seen;
	for (int i = 0; i < 3; ++i)
		capture.frame(Capture::Use::Measure, nullptr, &seen);
	check(seen.size() == 3, "repeated buffer");
	if (argc == 4) {
		lens.openMain();
		auto settle = [&](int position) {
			lens.move(position);
			// Discard requests already queued before the move and one transition frame.
			for (size_t i = 0; i <= capture.requests.size(); ++i)
				capture.frame(Capture::Use::Discard);
		};
		int peak = autofocus(lens.range.minimum, lens.range.maximum, [&](int p) {
			settle(p);
			return capture.frame(Capture::Use::Measure);
		});
		settle(peak);
		std::cout << "selected focus=" << peak << "\n";
	}
	capture.frame(Capture::Use::Save, &output);
	int ret = capture.cam->stop();
	capture.started = false;
	check(!ret, "stream stop failed");
	output.publish();
	return 0;
} catch (const std::exception &err) {
	std::cerr << err.what() << "\n";
	return 1;
}
