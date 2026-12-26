// SPDX-License-Identifier: LGPL-2.1-or-later
// The methods under test come from apps.patch. Only the suppliers are fakes.
#include <array>
#include <cassert>
#include <cerrno>
#include <cstring>
#include <functional>
#include <iostream>
#include <memory>
#include <set>
#include <utility>

#define LOG(cat, level) std::cerr << "\n"

struct FrameBuffer {};
struct V4L2Subdevice {
	enum Whence { ActiveFormat };
};
struct Format {
	int fourcc = 1, size = 2, planesCount = 1;
	struct Plane {
		int bpl = 3, size = 4;
	} planes[1];
};

struct Session {
	bool active = false;
	bool unlocked() { return !active; }
};

struct Lens {
	int pauses = 0, resumes = 0;
	void pause() { ++pauses; }
	void resume() { ++resumes; }
};

struct Video {
	int on = 0, off = 0, q = 0, failQ = -1, onError = 0, offError = 0;
	int set = 0, strideChange = 0;
	std::set<FrameBuffer *> buffers;
	std::function<void(FrameBuffer *)> callback;
	int setFormat(Format *format)
	{
		++set;
		format->planes[0].bpl += strideChange;
		return 0;
	}
	int queueBuffer(FrameBuffer *buffer)
	{
		if (++q == failQ)
			return -EIO;
		assert(buffers.insert(buffer).second);
		return 0;
	}
	int streamOn()
	{
		++on;
		return onError;
	}
	int streamOff()
	{
		++off;
		for (auto buffer : std::exchange(buffers, {}))
			callback(buffer);
		return offError;
	}
};

struct SimpleCameraData {
	Session session_;
	Video video;
	Video *video_ = &video;
	Lens lens_;
	bool paused_ = false, resuming_ = false, stopping_ = false, fault_ = false;
	std::set<FrameBuffer *> parked_;
	std::array<std::unique_ptr<FrameBuffer>, 4> conversionBuffers_;
	Format sensorFormat_, captureFormat_;
	int sensorTransform_ = 0;
	int clear = 0, linkError = 0, subdevError = 0;
	void clearIncompleteRequests() { ++clear; }
	int setupLinks(bool reapply)
	{
		assert(reapply);
		return linkError;
	}
	int setupFormats(Format *, V4L2Subdevice::Whence, int)
	{
		assert(!linkError);
		return subdevError;
	}

	int restoreRoute();
	int queueInternalBuffers();
	void failCapture(int);
	void sessionChanged(bool);
	void resumeWhenIdle();

	void start()
	{
		for (auto &p : conversionBuffers_)
			p = std::make_unique<FrameBuffer>();
		video.callback = [this](FrameBuffer *buffer) {
			if (!fault_) {
				assert(paused_);
				parked_.insert(buffer);
			}
		};
		assert(queueInternalBuffers() == 0);
	}
	void lock() { session_.active = true; sessionChanged(true); }
	void unlock() { session_.active = false; sessionChanged(false); }
	FrameBuffer *take() { return video.buffers.extract(video.buffers.begin()).value(); }
	void give(FrameBuffer *buffer) { parked_.insert(buffer); resumeWhenIdle(); }
};

#include "lifecycle.inc"

int main()
{
	{
		SimpleCameraData s;
		s.linkError = -EBUSY;
		assert(s.restoreRoute() == -EBUSY && s.video.set == 0);
		s.linkError = 0;
		s.subdevError = -EIO;
		assert(s.restoreRoute() == -EIO && s.video.set == 0);
		s.subdevError = 0;
		s.video.strideChange = 1;
		assert(s.restoreRoute() == -EINVAL);
		s.video.strideChange = 0;
		assert(s.restoreRoute() == 0);
	}
	{
		SimpleCameraData s;
		s.start();
		auto a = s.take(), b = s.take();
		s.lock();
		s.lock();
		assert(s.paused_ && s.video.off == 1 && s.parked_.size() == 2 && s.lens_.pauses == 1);
		s.unlock();
		assert(s.resuming_ && s.video.on == 0);
		s.give(a);
		assert(s.video.on == 0);
		s.lock();
		s.give(b);
		assert(s.video.on == 0 && !s.resuming_);
		s.unlock();
		s.unlock();
		assert(s.video.on == 1 && !s.paused_ && s.video.q == 8);
		assert(s.video.buffers.size() == 4 && s.lens_.resumes == 1);
	}
	{
		SimpleCameraData s;
		s.start();
		s.lock();
		s.sessionChanged(false);
		assert(s.paused_ && s.video.on == 0);
		s.stopping_ = true;
		s.unlock();
		assert(s.video.on == 0);
	}
	{
		SimpleCameraData s;
		s.start();
		s.video.offError = -EIO;
		s.lock();
		s.unlock();
		assert(s.fault_ && s.video.on == 0 && s.video.off == 1 && s.clear == 1);
	}
	{
		SimpleCameraData s;
		s.start();
		s.lock();
		s.video.onError = -EIO;
		s.unlock();
		s.unlock();
		assert(s.fault_ && s.video.on == 1 && s.video.off == 2 && s.video.q == 4 && s.clear == 1);
	}
	for (int i = 1; i <= 4; ++i) {
		SimpleCameraData s;
		s.start();
		s.lock();
		s.video.failQ = 4 + i;
		s.unlock();
		s.unlock();
		assert(s.fault_ && s.video.on == 1 && s.video.off == 2 && s.video.q == 4 + i);
		assert(s.clear == 1 && s.video.buffers.empty() && s.lens_.resumes == 0);
	}
	std::cout << "PASS route/stride, lock/unlock, inflight buffers, relock, stale event, "
		     "stop, STREAMOFF, STREAMON and QBUF 1..4 first errors\n";
}
