// Host QEMU test only. Uses the real C2 block implementation with in-memory planes.
#include "V4l2Decoder.h"
#include <C2BlockInternal.h>
#include <system/graphics.h>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>

using namespace droidloom::c2;
using namespace droidloom::v4l2c2;
#define CHECK(x)                                                 \
    do {                                                         \
        if (!(x)) {                                              \
            fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); \
            exit(1);                                             \
        }                                                        \
    } while (0)
constexpr uint32_t yuv = HAL_PIXEL_FORMAT_YCBCR_420_888;
constexpr uint32_t p010 = HAL_PIXEL_FORMAT_YCBCR_P010;
constexpr uint32_t surface = HAL_PIXEL_FORMAT_IMPLEMENTATION_DEFINED;
using Pixel = C2StreamPixelFormatInfo::output;
using Color = C2StreamColorInfo::output;
constexpr uint32_t kWidth = 128, kHeight = 128;
static auto reflector = std::make_shared<C2ReflectorHelper>();

struct Image final : C2GraphicAllocation {
    explicit Image(bool ten) : C2GraphicAllocation(kWidth, kHeight), ten(ten) {}
    const bool ten;
    uint8_t y[kHeight][288]{};
    uint8_t uv[kHeight / 2][304]{};
    int mappings = 0;
    c2_status_t map(C2Rect, C2MemoryUsage, C2Fence*, C2PlanarLayout* layout,
                    uint8_t** addr) override {
        ++mappings;
        layout->type = C2PlanarLayout::TYPE_YUV;
        layout->numPlanes = 3;
        layout->rootPlanes = 2;
        uint32_t s = ten ? 2 : 1;
        addr[0] = y[0];
        addr[1] = uv[0];
        addr[2] = uv[0] + s;
        for (int i = 0; i < 3; ++i) {
            auto& p = layout->planes[i];
            p = {i == 0   ? C2PlaneInfo::CHANNEL_Y
                 : i == 1 ? C2PlaneInfo::CHANNEL_CB
                          : C2PlaneInfo::CHANNEL_CR,
                 int(i ? s * 2 : s),
                 i ? 304 : 288,
                 i ? 2u : 1u,
                 i ? 2u : 1u,
                 s * 8,
                 ten ? 10u : 8u,
                 ten ? 6u : 0u,
                 C2PlaneInfo::NATIVE,
                 i ? 1u : 0u,
                 i == 2 ? s : 0u};
        }
        return C2_OK;
    }
    c2_status_t unmap(uint8_t**, C2Rect, C2Fence*) override {
        --mappings;
        return C2_OK;
    }
    C2Allocator::id_t getAllocatorId() const override { return 1; }
    const C2Handle* handle() const override { return nullptr; }
    bool equals(const std::shared_ptr<const C2GraphicAllocation>& o) const override {
        return o.get() == this;
    }
};

struct Bytes final : C2LinearAllocation {
    explicit Bytes(size_t n) : C2LinearAllocation(n), bytes(n, 0xaa) {}
    std::vector<uint8_t> bytes;
    c2_status_t map(size_t off, size_t size, C2MemoryUsage, C2Fence*, void** ptr) override {
        CHECK(off + size <= bytes.size());
        *ptr = bytes.data() + off;
        return C2_OK;
    }
    c2_status_t unmap(void*, size_t, C2Fence*) override { return C2_OK; }
    C2Allocator::id_t getAllocatorId() const override { return 2; }
    const C2Handle* handle() const override { return nullptr; }
    bool equals(const std::shared_ptr<C2LinearAllocation>& o) const override {
        return o.get() == this;
    }
};

struct Pool final : C2BlockPool {
    local_id_t getLocalId() const override { return BASIC_GRAPHIC; }
    C2Allocator::id_t getAllocatorId() const override { return 1; }
    std::vector<uint32_t> formats;
    std::shared_ptr<Image> last;
    c2_status_t p010Status = C2_OK;
    bool badLayout = false;
    c2_status_t fetchGraphicBlock(uint32_t w, uint32_t h, uint32_t fmt, C2MemoryUsage,
                                  std::shared_ptr<C2GraphicBlock>* block) override {
        CHECK(w == kWidth && h == kHeight);
        formats.push_back(fmt);
        if (fmt == p010 && p010Status != C2_OK) return p010Status;
        last = std::make_shared<Image>((fmt == p010) != badLayout);
        *block = _C2BlockFactory::CreateGraphicBlock(last);
        return *block ? C2_OK : C2_NO_MEMORY;
    }
};

void request(DecoderIntf& intf, uint32_t format) {
    Pixel param(0u, format);
    std::vector<std::unique_ptr<C2SettingResult>> failures;
    CHECK(intf.config({&param}, C2_MAY_BLOCK, &failures) == C2_OK && failures.empty());
    CHECK(intf.pixelFormat() == format);
}

void checkCaps(DecoderIntf& intf, bool enabled) {
    Pixel param(0u, yuv);
    auto field = C2ParamField::Make(param, param.value);
    std::vector<C2FieldSupportedValuesQuery> q{C2FieldSupportedValuesQuery::Possible(field)};
    CHECK(intf.querySupportedValues(q, C2_DONT_BLOCK) == C2_OK && q.front().status == C2_OK);
    std::set<uint32_t> formats;
    for (auto v : q.front().values.values) formats.insert(v.u32);
    CHECK(formats.count(p010) == size_t(enabled) && formats.count(surface) == size_t(enabled));
    CHECK(intf.pixelFormat() == yuv);
    if (enabled) {
        CHECK(formats.count(yuv));
        for (auto f : {surface, p010, yuv}) request(intf, f);
    }
}

std::unique_ptr<C2Work> task() {
    auto w = std::make_unique<C2Work>();
    w->worklets.push_back(std::make_unique<C2Worklet>());
    w->workletsProcessed = 0;
    w->input.flags = static_cast<C2FrameData::flags_t>(0);
    w->input.ordinal.frameIndex = 1;
    return w;
}

struct Run {
    std::shared_ptr<DecoderIntf> intf = std::make_shared<DecoderIntf>(
        reflector, DecoderIntf::Capabilities{DecoderCodec::HEVC, true});
    V4l2Decoder decoder{intf, 1};
    std::shared_ptr<Pool> pool = std::make_shared<Pool>();
    std::vector<uint8_t> source = std::vector<uint8_t>(320 * 240);
    explicit Run(uint32_t format) {
        request(*intf, format);
        decoder.mRequestedFormat = intf->pixelFormat();
        decoder.mCaptureBufs.push_back({0, source.data(), source.size(), false});
    }
    ~Run() {
        decoder.mCaptureBufs.clear();
        decoder.mOutputBufs.clear();
    }
    void frame(bool ten, uint32_t expected, size_t updates, c2_status_t status = C2_OK) {
        auto w = task();
        auto& layout = decoder.mCaptureLayout;
        layout = {
            ten ? V4L2_PIX_FMT_P010 : V4L2_PIX_FMT_NV12, 160, 160, 320, 0, 2, 2, kWidth, kHeight};
        for (size_t i = 0; i < source.size(); ++i) source[i] = uint8_t(i * 7);
        decoder.mInFlightIndices.insert(1);
        decoder.deliverDecodedFrame({0, 1, 0, 0, 1}, pool, &w);
        CHECK(decoder.mInFlightIndices.empty() && w->workletsProcessed == 1 && w->result == status);
        auto& out = w->worklets.front()->output;
        CHECK(out.configUpdate.size() == updates);
        if (status != C2_OK) {
            CHECK(out.buffers.empty());
            return;
        }
        CHECK(out.buffers.size() == 1 && intf->pixelFormat() == expected);
        CHECK(pool->last && pool->last->mappings == 0);
        if (updates >= 2) {
            CHECK(Pixel::From(out.configUpdate[0].get())->value == expected);
            CHECK(Color::From(out.configUpdate[1].get())->m.bitDepth == (ten ? 10u : 8u));
        }
        auto color = Color::AllocUnique(1u, 0u, 8u, C2Color::YUV_420);
        std::vector<std::unique_ptr<C2Param>> heap;
        CHECK(intf->query({color.get()}, {}, C2_MAY_BLOCK, &heap) == C2_OK);
        CHECK(color->m.bitDepth == (ten ? 10u : 8u));
        const size_t step = ten ? 2 : 1;
        const size_t y0 = 2 * 320 + 2 * step, uv0 = 161 * 320 + 2 * step;
        const size_t outStep = expected == p010 ? 2 : 1;
        for (size_t row = 0; row < kHeight; ++row)
            for (size_t x = 0; x < kWidth; ++x) {
                for (size_t b = 0; b < outStep; ++b) {
                    size_t index = row * 320 + x * step + step - outStep + b;
                    CHECK(pool->last->y[row][x * outStep + b] == source[y0 + index]);
                    if (row < kHeight / 2)
                        CHECK(pool->last->uv[row][x * outStep + b] == source[uv0 + index]);
                }
            }
    }
};

// Appended to the -73 qcheck block fixtures, in the QEMU binary only.
// Real Codec2 blocks own dup'd memfds. Only the video ioctl is simulated.
#include <C2AllocatorGralloc.h>
#include <C2FenceFactory.h>
#include <C2IgbaBufferPriv.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cstdarg>
#include <chrono>

using Alloc = android::C2PlatformAllocatorStore;
constexpr uint32_t capture = V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
constexpr uint32_t count = 14;
constexpr uint64_t displayUsage = 0x900;
static struct {
    int fd;
    uint32_t width, height, format, mem, queued, releases, maps, unmaps;
    int failQ, failOff, failOn, failRelease, shortCount, badOffset;
    uint32_t disowned, returned, live, nextCapture;
    std::vector<MmapBuffer>* output;
    bool last, stopped, started;
    uint64_t inode[24];
    uint32_t pitch() const { return ((width + 127u) & ~127u) * (format == V4L2_PIX_FMT_P010 ? 2 : 1); }
    uint32_t rows() const { return (height + 31u) & ~31u; }
    uint32_t bytes() const { return pitch() * rows() * 3 / 2; }
} sim;

// QEMU has no Binder or AHardwareBuffer service. Replace only the IGBA
// metadata lifecycle. Use the real libcodec2_vndk DisownIgbaBlock and
// inspect its result when the last reference would return a lease.
C2IgbaBlockPoolData::C2IgbaBlockPoolData(const AHardwareBuffer* buffer,
                                         std::shared_ptr<C2IgbaInterface>& igba)
    : mOwned(true), mBuffer(buffer), mIgba(igba) { ++sim.live; }

_C2BlockPoolData::type_t C2IgbaBlockPoolData::getType() const { return TYPE_AHWBUFFER; }

C2IgbaBlockPoolData::~C2IgbaBlockPoolData() {
    if (sim.output) {
        CHECK(sim.output->empty());
        CHECK(fcntl(sim.fd, F_GETFD) == -1 && errno == EBADF);
    }
    CHECK(sim.live);
    --sim.live;
    if (mOwned) ++sim.returned;
    else ++sim.disowned;
}

static uint64_t inodeOf(int fd) {
    struct stat info{};
    CHECK(fstat(fd, &info) == 0);
    return info.st_ino;
}

extern "C" int __wrap_ioctl(int fd, unsigned int request, ...) {
    va_list params;
    va_start(params, request);
    void* arg = va_arg(params, void*);
    va_end(params);
    CHECK(fd == sim.fd);
    errno = EIO;
    switch (request) {
        case VIDIOC_G_FMT:
        case VIDIOC_S_FMT: {
            auto& p = static_cast<v4l2_format*>(arg)->fmt.pix_mp;
            p.width = sim.pitch() / (sim.format == V4L2_PIX_FMT_P010 ? 2 : 1);
            p.height = sim.rows();
            p.pixelformat = sim.format;
            p.num_planes = 1;
            p.plane_fmt[0].sizeimage = sim.bytes();
            p.plane_fmt[0].bytesperline = sim.pitch();
            return 0;
        }
        case VIDIOC_G_SELECTION:
            static_cast<v4l2_selection*>(arg)->r = {0, 0, sim.width, sim.height};
            return 0;
        case VIDIOC_G_CTRL:
            static_cast<v4l2_control*>(arg)->value = count - 4;
            return 0;
        case VIDIOC_REQBUFS: {
            auto& req = *static_cast<v4l2_requestbuffers*>(arg);
            if (req.type != capture) return 0;
            if (req.count) {
                CHECK(req.count == count && !sim.mem);
                sim.mem = req.memory;
                if (sim.mem == V4L2_MEMORY_DMABUF && sim.shortCount) req.count--;
                if (sim.mem == V4L2_MEMORY_MMAP)
                    CHECK(ftruncate(fd, sim.bytes() * count) == 0);
            } else {
                CHECK(!sim.mem || sim.mem == req.memory);
                if (sim.failRelease && req.memory == V4L2_MEMORY_DMABUF) return -1;
                sim.mem = 0;
                sim.queued = 0;
                sim.releases += req.memory == V4L2_MEMORY_DMABUF;
            }
            return 0;
        }
        case VIDIOC_QUERYBUF: {
            auto& b = *static_cast<v4l2_buffer*>(arg);
            CHECK(sim.mem == V4L2_MEMORY_MMAP);
            b.m.planes[0].length = sim.bytes();
            b.m.planes[0].m.mem_offset = b.index * sim.bytes();
            return 0;
        }
        case VIDIOC_QBUF: {
            auto& b = *static_cast<v4l2_buffer*>(arg);
            CHECK(b.type == capture && b.memory == sim.mem && b.length == 1 && b.index < count);
            CHECK(!(sim.queued & (1u << b.index)));
            if (sim.mem == V4L2_MEMORY_DMABUF) {
                CHECK(b.m.planes[0].length == sim.bytes() && !b.m.planes[0].data_offset);
                if (int(b.index + 1) == sim.failQ) return -1;
                sim.inode[b.index] = inodeOf(b.m.planes[0].m.fd);
            }
            sim.queued |= 1u << b.index;
            return 0;
        }
        case VIDIOC_DQBUF: {
            auto& b = *static_cast<v4l2_buffer*>(arg);
            if (b.type != capture) {
                errno = EAGAIN;
                return -1;
            }
            CHECK(sim.nextCapture < count);
            b.index = sim.nextCapture;
            CHECK(b.memory == sim.mem && (sim.queued & (1u << b.index)));
            sim.queued &= ~(1u << b.index);
            b.m.planes[0].bytesused = sim.bytes();
            b.m.planes[0].data_offset = sim.badOffset;
            b.timestamp.tv_usec = 1;
            if (sim.last) b.flags = V4L2_BUF_FLAG_LAST;
            return 0;
        }
        case VIDIOC_STREAMOFF:
            if (sim.failOff == 1 || uint32_t(sim.failOff) == *static_cast<uint32_t*>(arg)) return -1;
            if (*static_cast<uint32_t*>(arg) == capture) sim.queued = 0;
            return 0;
        case VIDIOC_STREAMON:
            if (*static_cast<uint32_t*>(arg) == capture) {
                CHECK(sim.queued == (1u << count) - 1);
                if (sim.failOn) return -1;
            }
            return 0;
        case VIDIOC_DQEVENT:
            errno = EAGAIN;
            return -1;
        case VIDIOC_DECODER_CMD:
            if (static_cast<v4l2_decoder_cmd*>(arg)->cmd == V4L2_DEC_CMD_STOP) {
                sim.stopped = sim.last = true;
            } else {
                CHECK(sim.stopped && sim.queued == (1u << count) - 1);
                sim.started = true;
            }
            return 0;
        default: CHECK(false);
    }
    return -1;
}

enum Fault { Normal, Short, Offset, Stride, Split, Tiled, Modifier, Protected, Magic,
             UVSize, WrongFormat, Repeat, WrongFDs, PlaneCount, Truncated, BadMetadata, NoMetadata };
struct Graphic final : C2GraphicAllocation {
    C2Handle* wrapped;
    std::vector<uint8_t> data;
    Graphic(Fault fault, int reuseFd)
        : C2GraphicAllocation(sim.width, sim.height) {
        auto h = fault == NoMetadata ? native_handle_create(2, 34) : native_handle_create(3, 33);
        CHECK(h);
        auto p = h->data;
        memset(p, 0, 36 * sizeof(int));
        p[0] = reuseFd >= 0 ? dup(reuseFd) : memfd_create("y", MFD_CLOEXEC);
        p[1] = fault == Split ? memfd_create("uv", MFD_CLOEXEC) : dup(p[0]);
        p[2] = fault == NoMetadata ? 0 : memfd_create("metadata", MFD_CLOEXEC);
        CHECK(p[0] >= 0 && p[1] >= 0 && p[2] >= 0);
        CHECK(ftruncate(p[0], sim.bytes() + 12288 - (fault == Short)) == 0);
        p[5] = sim.pitch();
        p[6] = sim.pitch() + (fault == Stride);
        p[10] = sim.pitch() * sim.rows() + (fault == Offset);
        p[13] = sim.pitch() * sim.rows();
        p[14] = sim.bytes() + 12288 - p[13];
        if (fault == UVSize) p[14] = 1;
        p[18] = sim.width;
        p[19] = sim.height;
        p[20] = fault == WrongFormat ? V4L2_PIX_FMT_NV21 : V4L2_PIX_FMT_NV12;
        p[21] = fault == Tiled;
        p[22] = fault == Modifier;
        p[26] = fault == Magic ? 0 : 0xabcddcbau;
        p[29] = fault == Protected ? GRALLOC_USAGE_PROTECTED : displayUsage;
        p[31] = fault == PlaneCount ? 1 : 2;
        p[32] = fault == WrongFDs || fault == NoMetadata ? 0 : 4096;
        p[34] = sim.bytes() + 12288 + p[32];
        if (fault == BadMetadata) p[32] = p[34] + 1;
        if (fault == Truncated) --h->numInts;
        wrapped = android::WrapNativeCodec2AhwbHandle(
                h, sim.width, sim.height, yuv, displayUsage, sim.pitch(), inodeOf(p[0]));
        CHECK(wrapped);
        native_handle_close(h);
        native_handle_delete(h);
    }
    ~Graphic() override {
        native_handle_close(wrapped);
        native_handle_delete(wrapped);
    }
    c2_status_t map(C2Rect, C2MemoryUsage, C2Fence*, C2PlanarLayout* layout,
                    uint8_t** addr) override {
        ++sim.maps;
        data.resize(sim.bytes(), 0x5a);
        addr[0] = data.data();
        addr[1] = addr[0] + sim.pitch() * sim.rows();
        addr[2] = addr[1] + 1;
        layout->type = C2PlanarLayout::TYPE_YUV;
        layout->numPlanes = 3;
        layout->rootPlanes = 2;
        for (int i = 0; i < 3; ++i) {
            layout->planes[i] = {i == 0 ? C2PlaneInfo::CHANNEL_Y :
                                  i == 1 ? C2PlaneInfo::CHANNEL_CB : C2PlaneInfo::CHANNEL_CR,
                                  i ? 2 : 1, int(sim.pitch()), i ? 2u : 1u, i ? 2u : 1u,
                                  8, 8, 0, C2PlaneInfo::NATIVE, i ? 1u : 0u, i == 2 ? 1u : 0u};
        }
        return C2_OK;
    }
    c2_status_t unmap(uint8_t**, C2Rect, C2Fence*) override {
        ++sim.unmaps;
        return C2_OK;
    }
    C2Allocator::id_t getAllocatorId() const override { return Alloc::IGBA; }
    const C2Handle* handle() const override { return wrapped; }
    bool equals(const std::shared_ptr<const C2GraphicAllocation>& other) const override {
        return other.get() == this;
    }
};

struct GraphicsPool final : C2BlockPool {
    Fault fault = Normal;
    bool missingData = false;
    uint32_t limit = 0;
    int firstFd = -1, calls = 0, blocked = 0;
    int polls = 0, fenceFd = -1;
    std::weak_ptr<C2GraphicBlock> pending;
    c2_status_t fetchGraphicBlock(uint32_t w, uint32_t h, uint32_t fmt, C2MemoryUsage usage,
                                  std::shared_ptr<C2GraphicBlock>* block, C2Fence* fence) override {
        ++polls;
        const auto status = fetchGraphicBlock(w, h, fmt, usage, block);
        if (status == C2_OK && fenceFd >= 0) {
            *fence = _C2FenceFactory::CreatePipeFence(dup(fenceFd));
            CHECK(fence->valid());
            pending = *block;
        }
        return status;
    }
    C2Allocator::id_t allocator = Alloc::IGBA;
    local_id_t id = 17;
    local_id_t getLocalId() const override { return id; }
    C2Allocator::id_t getAllocatorId() const override { return allocator; }
    c2_status_t fetchGraphicBlock(uint32_t w, uint32_t h, uint32_t fmt, C2MemoryUsage usage,
                                  std::shared_ptr<C2GraphicBlock>* block) override {
        CHECK(w == sim.width && h == sim.height && fmt == yuv);
        if (++calls == blocked || (limit && sim.live >= limit)) return C2_BLOCKING;
        if (usage.expected & (1u << 22)) {
            CHECK((usage.expected & displayUsage) == displayUsage);
            CHECK(android::C2AndroidMemoryUsage(usage).asGrallocUsage() == 0x400933);
        }
        auto allocation = std::make_shared<Graphic>(fault, fault == Repeat ? firstFd : -1);
        if (calls == 1) firstFd = allocation->handle()->data[0];
        std::shared_ptr<C2IgbaInterface> igba;
        std::shared_ptr<_C2BlockPoolData> data;
        if (allocator == Alloc::IGBA && !missingData)
            data = std::make_shared<C2IgbaBlockPoolData>(nullptr, igba);
        *block = _C2BlockFactory::CreateGraphicBlock(allocation, data);
        return *block ? C2_OK : C2_NO_MEMORY;
    }
};

static auto stagingPool() {
    auto pool = std::make_shared<GraphicsPool>();
    pool->allocator = Alloc::GRALLOC;
    pool->id = C2BlockPool::BASIC_GRAPHIC;
    return pool;
}

struct Case {
    std::shared_ptr<DecoderIntf> intf;
    V4l2Decoder decoder;
    std::shared_ptr<GraphicsPool> pool = std::make_shared<GraphicsPool>();
    explicit Case(DecoderCodec codec = DecoderCodec::HEVC, uint64_t usage = displayUsage)
        : intf(std::make_shared<DecoderIntf>(reflector, DecoderIntf::Capabilities{codec, true, true})),
          decoder(intf, 1) {
        sim = {};
        sim.fd = decoder.mDev.mFd = memfd_create("ioctl", MFD_CLOEXEC);
        CHECK(sim.fd >= 0);
        sim.width = 1280;
        sim.height = 720;
        sim.format = V4L2_PIX_FMT_NV12;
        decoder.mInitialized = decoder.mOutputStreaming = true;
        request(*intf, surface);
        configure(usage);
    }
    void pinOutput() {
        CHECK(ftruncate(sim.fd, 4096) == 0);
        void* addr = mmap(nullptr, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, sim.fd, 0);
        CHECK(addr != MAP_FAILED);
        decoder.mOutputBufs.push_back({0, addr, 4096, true});
        sim.output = &decoder.mOutputBufs;
    }
    void configure(uint64_t usage) {
        C2StreamUsageTuning::output consumer(0u, usage);
        auto pools = C2PortBlockPoolsTuning::output::AllocUnique({pool->id});
        std::vector<std::unique_ptr<C2SettingResult>> failures;
        CHECK(intf->config({&consumer, pools.get()}, C2_MAY_BLOCK, &failures) == C2_OK);
        CHECK(failures.empty() && intf->outputTarget().usage == usage);
        CHECK(intf->outputTarget().pool == pool->id);
    }
    void setup(bool direct) {
        CHECK(decoder.setupCaptureQueue(pool));
        CHECK(sim.mem == (direct ? V4L2_MEMORY_DMABUF : V4L2_MEMORY_MMAP));
        if (direct && pool->allocator == Alloc::IGBA) CHECK(pool->polls >= int(count));
        CHECK(decoder.mSurfaceSlots.empty() == !direct);
        CHECK(decoder.mCaptureBufs.size() == count);
    }
    auto frame(bool success = true) {
        auto w = task();
        decoder.mInFlightIndices.insert(1);
        bool last = false;
        CHECK(decoder.drainCaptureOnce(pool, &w, &last) && !last);
        CHECK(w->workletsProcessed == 1 && decoder.mInFlightIndices.empty());
        auto& output = w->worklets.front()->output;
        if (!success) {
            CHECK(w->result == C2_CORRUPTED && output.buffers.empty());
        } else {
            CHECK(w->result == C2_OK && output.buffers.size() == 1);
            const auto block = output.buffers[0]->data().graphicBlocks().front();
            CHECK(block.crop().width == sim.width && block.crop().height == sim.height);
            CHECK(output.ordinal.frameIndex.peeku() == 1 && intf->pixelFormat() == yuv);
        }
        return w;
    }
};

static uint64_t outputInode(const std::unique_ptr<C2Work>& w) {
    auto block = w->worklets.front()->output.buffers.front()->data().graphicBlocks().front();
    return inodeOf(block.handle()->data[0]);
}

int main() {
    setbuf(stdout, nullptr);
    // Mirror a finite GraphicsTracker budget. The allocator counts both
    // the driver's leases and the pictures still owned by the application.
    for (uint32_t limit : {16u, 18u}) {
        Case t;
        auto& d = t.decoder;
        t.pool->limit = limit;
        t.setup(true);
        d.mStagingPool = stagingPool();
        std::vector<std::unique_ptr<C2Work>> held;
        for (uint32_t i = 0; i < count; ++i) {
            sim.nextCapture = i;
            auto w = t.frame();
            if (i >= count - (limit - count + 1)) held.push_back(std::move(w));
        }
        CHECK(sim.live == limit && d.mDeferred.size() == 1 && d.mDeferrals == 1);
        CHECK(!d.mCaptureBufs.back().queued && !d.mSurfaceSlots.back().block);
        // Do not return a parked index from DQBUF. The old implementation
        // staged it and then timed out trying to copy into the full pool.
        sim.nextCapture = 0;
        auto next = t.frame();
        CHECK(d.mDirectFrames == count + 1 && !d.mCopiedFrames && !sim.maps);
        CHECK(d.mDeferred.size() == 2 && sim.live == limit && !d.mPressureDrops);
        for (const auto& frame : held)
            for (const auto& mb : d.mCaptureBufs)
                if (mb.queued) CHECK(sim.inode[mb.index] != outputInode(frame));
        held.clear();
        next.reset();
        for (uint32_t i : {1u, 2u}) {
            sim.nextCapture = i;
            t.frame();
        }
        CHECK(d.mDeferred.empty() && sim.queued == (1u << count) - 1);
        CHECK(!d.mCopiedFrames && !sim.maps && !d.mPressureDrops);
        CHECK(d.onStop() == C2_OK && !sim.live);
    }
    puts("PASS 16/18 lease limits, retained frames, direct delivery and full queue recovery");
    for (bool flush : {true, false}) {
        Case t;
        auto& d = t.decoder;
        t.pool->limit = 16;
        t.setup(true);
        std::vector<std::unique_ptr<C2Work>> held;
        for (uint32_t i = 0; i < 3; ++i) {
            sim.nextCapture = i;
            held.push_back(t.frame());
        }
        CHECK(d.mDeferred.size() == 1);
        held.clear();
        if (flush) {
            CHECK(d.onFlush() == C2_OK);
        } else {
            sim.nextCapture = 3;
            auto w = task();
            d.mInFlightIndices.insert(1);
            d.drainHardware(t.pool, &w);
            CHECK(sim.started && w->result == C2_OK);
        }
        CHECK(d.mDeferred.empty() && sim.queued == (1u << count) - 1);
        CHECK(d.onStop() == C2_OK && !sim.live);
    }
    puts("PASS flush and LAST restore every parked index exactly once");
    {
        Case t;
        auto& d = t.decoder;
        t.pool->limit = 16;
        t.setup(true);
        d.mStagingPool = stagingPool();
        std::vector<std::unique_ptr<C2Work>> held;
        for (uint32_t i = 0; i < 7; ++i) {
            sim.nextCapture = i;
            held.push_back(t.frame());
            CHECK(uint32_t(__builtin_popcount(sim.queued)) >= d.mMinCaptureBufs);
        }
        CHECK(d.mDeferred.size() == 4 && d.mSurfaceSlots[6].staging && sim.live == 16);
        auto w = task();
        w->input.flags = C2FrameData::FLAG_END_OF_STREAM;
        d.mInFlightIndices.insert(1);
        bool last = false;
        const int before = t.pool->polls;
        CHECK(d.drainCaptureOnce(t.pool, &w, &last) && !last);
        CHECK(w->workletsProcessed == 1 && d.mInFlightIndices.empty());
        const auto& out = w->worklets.front()->output;
        CHECK(w->result == C2_OK && out.buffers.empty() && !d.mErrorSignalled);
        CHECK((out.flags & C2FrameData::FLAG_DROP_FRAME) &&
              (out.flags & C2FrameData::FLAG_END_OF_STREAM));
        CHECK(d.mPressureDrops == 1 && !sim.maps && t.pool->polls - before < 50);
        held.clear();
        t.frame();
        CHECK(d.mCopiedFrames == 1 && !d.mSurfaceSlots[6].staging);
        CHECK(d.onStop() == C2_OK && !sim.live);
    }
    puts("PASS minimum queue depth, bounded staged drop, EOS preservation and resumed output");
    CHECK(android::C2AndroidMemoryUsage::FromGrallocUsage(displayUsage).expected == displayUsage);
    for (auto codec : {DecoderCodec::HEVC, DecoderCodec::AVC, DecoderCodec::VP9, DecoderCodec::AV1}) {
        Case t(codec);
        auto& d = t.decoder;
        t.setup(true);
        CHECK(d.mCaptureLayout.bytesPerLine == 1280 && d.mCaptureLayout.height == 736);
        auto old = sim.inode[0];
        auto first = t.frame();
        CHECK(outputInode(first) == old && sim.inode[0] != old);
        CHECK(first->worklets.front()->output.configUpdate.size() ==
              (codec == DecoderCodec::AVC ? 2u : 3u));
        for (int i = 1; i < 24; ++i) {
            auto previous = sim.inode[0];
            auto frame = t.frame();
            CHECK(outputInode(frame) == previous && sim.inode[0] != previous);
            CHECK(frame->worklets.front()->output.configUpdate.empty());
            CHECK(outputInode(first) == old);
        }
        CHECK(d.mDirectFrames == 24 && !d.mCopiedFrames && !sim.maps);
        CHECK(d.onFlush() == C2_OK && sim.inode[0] != old && outputInode(first) == old);
        auto w = task();
        d.mInFlightIndices.insert(1);
        auto last = sim.inode[0];
        d.drainHardware(t.pool, &w);
        CHECK(sim.started && sim.inode[0] != last && outputInode(w) == last);
        sim.last = false;
        sim.width = 640;
        sim.height = 480;
        t.setup(true);
        CHECK(sim.releases == 1 && !sim.maps && !d.mDirectFrames);
        t.frame();
        sim.format = V4L2_PIX_FMT_P010;
        if (codec != DecoderCodec::AVC) t.setup(false);
        CHECK(d.onStop() == C2_OK && t.intf->pixelFormat() == surface);
        CHECK(!sim.mem && d.mSurfaceSlots.empty() && !d.mSurfacePool && outputInode(first) == old);
    }
    puts("PASS AVC/HEVC/VP9/AV1 display usage, 4x24 NV12 1280x720 direct deliveries, 0 maps/copies");
    puts("PASS retained output leases, flush, EOS LAST restart, 640x480, P010 switch and stop");
    for (auto fault : {Short, Offset, Stride, Split, Tiled, Modifier, Protected, Magic, UVSize,
                       WrongFormat, Repeat, WrongFDs, PlaneCount, Truncated, BadMetadata}) {
        Case t;
        t.pool->fault = fault;
        t.setup(false);
        CHECK(!sim.releases && !t.decoder.mSurfacePool);
    }
    {
        Case t;
        t.pool->blocked = 12;
        t.setup(false);
        t.frame();
        CHECK(sim.maps == 1 && sim.unmaps == 1 && t.decoder.mCopiedFrames == 1);
    }
    {
        Case t;
        sim.shortCount = 1;
        t.setup(false);
        CHECK(sim.releases == 1);
    }
    {
        Case t;
        sim.failQ = 4;
        t.setup(false);
        CHECK(sim.releases == 1);
    }
    {
        Case t;
        t.pool->allocator = Alloc::GRALLOC;
        t.setup(false);
        CHECK(t.pool->calls == 0);
    }
    {
        Case t(DecoderCodec::HEVC, displayUsage | uint64_t(C2MemoryUsage::READ_PROTECTED));
        t.setup(false);
        CHECK(t.pool->calls == 0);
    }
    {
        Case t;
        t.pool->fault = NoMetadata;
        t.setup(true);
        t.frame();
    }
    puts("PASS 15 exclusions, sidecar/no sidecar, pool pressure, short queue, import rollback, ByteBuffer");
    {
        Case t;
        CHECK(t.intf->outputDelay() == 12);
        int fds[2];
        CHECK(pipe(fds) == 0);
        t.pool->fenceFd = fds[0];
        t.setup(false);
        CHECK(t.pool->polls == 1 && t.pool->pending.expired() && !sim.maps);
        CHECK(!t.decoder.trySurfaceCapture(t.pool, count + 1) && t.pool->calls == 1);
        auto w = task();
        t.decoder.mInFlightIndices.insert(1);
        bool last = false;
        auto start = std::chrono::steady_clock::now();
        CHECK(t.decoder.drainCaptureOnce(t.pool, &w, &last) && !last);
        CHECK(std::chrono::steady_clock::now() - start < std::chrono::seconds(2));
        CHECK(w->result == C2_TIMED_OUT && w->workletsProcessed == 1);
        CHECK(w->worklets.front()->output.buffers.empty() && !sim.maps && t.pool->pending.expired());
        CHECK(t.pool->polls > 1 && t.pool->polls < 45 && t.decoder.mInFlightIndices.empty());
        CHECK(write(fds[1], "x", 1) == 1);
        t.setup(true);
        CHECK(!t.pool->pending.expired());
        t.decoder.mStagingPool = stagingPool();
        t.decoder.mMinCaptureBufs = count; // Exercise fence fallback at minimum depth.
        char unused;
        CHECK(read(fds[0], &unused, 1) == 1);
        t.frame();
        CHECK(t.pool->pending.expired() && t.decoder.mSurfaceSlots[0].staging && !sim.maps);
        CHECK(write(fds[1], "x", 1) == 1);
        t.frame();
        CHECK(!t.decoder.mSurfaceSlots[0].staging && sim.maps == 2);
        close(fds[0]);
        close(fds[1]);
    }
    puts("PASS IGBA poll, acquire fence timeout/release, delivery deadline, recovery and 14-slot bound");
    for (bool hidl : {true, false}) {
        Case t;
        if (hidl) t.pool->allocator = Alloc::BUFFERQUEUE;
        else t.pool->missingData = true;
        t.setup(false);
        CHECK(t.pool->calls == (hidl ? 0 : 1));
    }
    for (bool failStart : {true, false}) {
        Case t;
        sim.failOn = failStart;
        sim.failRelease = failStart;
        sim.failOff = failStart ? 0 : int(capture);
        t.pinOutput();
        CHECK(t.decoder.setupCaptureQueue(t.pool) == !failStart);
        CHECK(t.decoder.onStop() == C2_CORRUPTED);
        CHECK(sim.disowned == count && !sim.returned && !sim.releases && sim.queued);
        CHECK(t.decoder.mSurfaceSlots.empty() && !t.decoder.mSurfacePool);
    }
    for (bool failRelease : {true, false}) {
        Case t;
        t.setup(true);
        t.pinOutput();
        sim.failRelease = failRelease;
        sim.failOff = failRelease ? 0 : int(V4L2_BUF_TYPE_VIDEO_OUTPUT_MPLANE);
        CHECK(t.decoder.onStop() == C2_CORRUPTED);
        CHECK(!sim.disowned && sim.returned == count && !sim.queued);
    }
    {
        Case t;
        t.setup(true);
        t.decoder.mMinCaptureBufs = count; // Exercise mandatory staging without spare slots.
        t.pool->blocked = count + 1;
        t.decoder.mStagingPool = stagingPool();
        auto published = t.frame();
        CHECK(t.decoder.mSurfaceSlots[0].staging);
        t.pinOutput();
        sim.failOff = 1;
        CHECK(t.decoder.onFlush() == C2_CORRUPTED);
        CHECK(sim.disowned == count - 1 && !sim.returned && !t.decoder.mStagingPool);
        published.reset();
        CHECK(sim.returned == 1 && sim.disowned == count - 1);
    }
    {
        Case t;
        t.setup(true);
        CHECK(t.decoder.onStop() == C2_OK && sim.releases == 1);
        CHECK(sim.returned == count && !sim.disowned);
    }
    puts("PASS OUTPUT unmap before failed retirement, IGBA disown, private staging, normal returns");
    for (bool changePool : {false, true}) {
        Case t;
        t.setup(true);
        auto& d = t.decoder;
        auto oldPool = t.pool;
        d.mStagingPool = stagingPool();
        if (changePool) {
            t.pool = std::make_shared<GraphicsPool>();
            t.pool->id = 21;
        }
        t.configure(changePool ? displayUsage : 0x100);
        CHECK(d.currentPool(*t.pool) && d.currentPool(*oldPool) == !changePool);
        auto old = sim.inode[0];
        auto w = t.frame();
        CHECK(outputInode(w) != old && !d.mSurfacePool && d.mSurfaceSlots[0].staging);
        CHECK(d.mCopiedFrames == 1 && d.mDirectFrames == 0 && sim.maps == 2);
        CHECK(d.onFlush() == C2_OK);
        for (const auto& slot : d.mSurfaceSlots) CHECK(slot.staging);
        t.configure(displayUsage);
        t.setup(true);
        t.frame();
        CHECK(d.mDirectFrames == 1 && d.mCopiedFrames == 0);
    }
    puts("PASS usage and output-pool changes retire old leases, flush, renegotiation");
    {
        Case t;
        t.setup(true);
        auto& d = t.decoder;
        d.mStagingPool = stagingPool();
        t.decoder.mMinCaptureBufs = count; // Exercise mandatory staging without spare slots.
        t.pool->blocked = count + 1;
        t.frame();
        CHECK(d.mSurfaceSlots[0].staging && !sim.maps);
        auto staging = sim.inode[0];
        auto copied = t.frame();
        CHECK(outputInode(copied) != staging && sim.inode[0] != staging);
        CHECK(!d.mSurfaceSlots[0].staging && sim.maps == 2 && sim.unmaps == 2);
        t.frame();
        CHECK(d.mDirectFrames == 2 && d.mCopiedFrames == 1 && sim.maps == 2);
        sim.badOffset = 1;
        t.frame(false);
        CHECK(d.mDirectFrames == 2);
        sim.failOff = 1;
        CHECK(d.onFlush() == C2_CORRUPTED && d.mSurfaceSlots.empty() && !d.mStagingPool);
        CHECK(d.hardwarePollFd() < 0 && d.mErrorSignalled);
    }
    {
        Case t;
        t.setup(true);
        sim.failQ = 1;
        auto w = task();
        t.decoder.mInFlightIndices.insert(1);
        bool last = false;
        CHECK(!t.decoder.drainCaptureOnce(t.pool, &w, &last));
        CHECK(t.decoder.mErrorSignalled && !t.decoder.mSurfacePool && !sim.mem);
        CHECK(t.decoder.mCaptureBufs.empty() && t.decoder.mSurfaceSlots.empty());
    }
    puts("PASS temporary pressure copy and recovery, offset rejection, STREAMOFF and QBUF ownership");
    {
        Run r(surface);
        r.frame(false, yuv, 3);
        r.frame(true, p010, 2);
        r.frame(false, yuv, 2);
    }
    puts("PASS legacy MMAP NV12/P010/NV12 crop and independent stride sample comparison");
}
