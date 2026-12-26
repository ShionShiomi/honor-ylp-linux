// SPDX-License-Identifier: LGPL-2.1-or-later
// Host only. Run the real SoftISP IPA on synthetic V4L2 controls and statistics.
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include <linux/v4l2-controls.h>
#include <libcamera/control_ids.h>
#include <libcamera/ipa/softisp_ipa_interface.h>

#include "libcamera/internal/shared_mem_object.h"
#include "libcamera/internal/software_isp/debayer_params.h"
#include "libcamera/internal/software_isp/swisp_stats.h"
#include "denoise.h"

using namespace libcamera;
using namespace libcamera::controls::draft;

#define CHECK(cond) do { if (!(cond)) throw std::runtime_error(#cond); } while (0)

struct Sensor {
	const char *name;
	unsigned int width, height;
	unsigned int hts, rate;
	int vts, exposureMin, exposureMax, exposureDefault;
	int unit, gainMax, gainDefault;
	unsigned int low, high;
};

static constexpr Sensor sensors[] = {
	{ "ov08x40", 1920, 1200, 3000, 400000000, 4444, 4, 4442, 512, 128, 1984, 128, 5, 17 },
	{ "ov13b10", 4208, 3120, 4704, 448000000, 3196, 4, 3188, 3088, 128, 1984, 992, 4, 14 },
	{ "sc202cs", 1600, 1200, 1792, 67200000, 1250, 1, 1244, 1244, 1024, 16384, 1024, 6, 18 },
};

static void run(const Sensor &s, const std::string &dir)
{
	const auto direction = ControlId::Direction::In | ControlId::Direction::Out;
	Control<int32_t> exposure(V4L2_CID_EXPOSURE, "Exposure", "V4L2", direction);
	Control<int32_t> gain(V4L2_CID_ANALOGUE_GAIN, "Gain", "V4L2", direction);
	Control<int32_t> blank(V4L2_CID_VBLANK, "VBlank", "V4L2", direction);
	ControlIdMap ids = {
		{ exposure.id(), &exposure }, { gain.id(), &gain }, { blank.id(), &blank },
	};
	int vb = s.vts - s.height;
	ControlInfoMap sensor({
		{ &exposure, ControlInfo(s.exposureMin, s.exposureMax, s.exposureDefault) },
		{ &gain, ControlInfo(s.unit, s.gainMax, s.gainDefault) },
		{ &blank, ControlInfo(vb, 32767 - static_cast<int>(s.height), vb) },
	}, ids);
	IPACameraSensorInfo info{};
	info.model = s.name;
	info.bitsPerPixel = 10;
	info.pixelRate = s.rate;
	info.outputSize = Size(s.width, s.height);
	info.minLineLength = info.maxLineLength = s.hts;
	info.minFrameLength = s.vts;
	info.maxFrameLength = 32767;
	SharedMemObject<SwIspStats> stats("ylp-test-stats");
	SharedMemObject<DebayerParams> params("ylp-test-params");
	CHECK(stats && params);
	ControlInfoMap controlsMap;
	bool ccm = false, lsc = false;
	using Ipa = ipa::softisp::IPASoftIspInterface;
	std::unique_ptr<Ipa> isp(static_cast<Ipa *>(ipaCreate()));
	CHECK(isp->init({ dir + "/" + s.name + ".yaml", s.name }, stats.fd(),
			params.fd(), info, sensor, &controlsMap, &ccm, &lsc) == 0);
	CHECK(ccm && !lsc);
	CHECK(controlsMap.count(&controls::AwbEnable));
	CHECK(controlsMap.count(&controls::AeEnable));
	CHECK(controlsMap.count(&NoiseReductionMode));
	CHECK(controlsMap.at(&controls::AnalogueGain).min().get<float>() == 1.0f);
	CHECK(controlsMap.at(&controls::AnalogueGain).max().get<float>() ==
	      static_cast<float>(s.gainMax) / s.unit);
	ControlList output, metadata;
	unsigned int frame = 0;
	isp->setSensorControls.connect(&output, [&](const ControlList &values) { output = values; });
	isp->metadataReady.connect(&metadata, [&](uint32_t n, const ControlList &values) {
		CHECK(n == frame);
		metadata = values;
	});

	for (bool dark : { false, true }) {
		CHECK(isp->configure({ sensor }, &controlsMap) == 0);
		CHECK(isp->start() == 0);
		ControlList input(sensor);
		input.set(exposure, static_cast<int>(10000.0 * s.rate / (s.hts * 1e6)));
		input.set(gain, 2 * s.unit);
		const int before = input.get(exposure).value() * input.get(gain).value();
		float initialRed = 0;
		float steadyRed = 0, warmRed = 0, warmBlue = 0;
		for (frame = 0; frame < 8; ++frame) {
			ControlList request(controls::controls);
			if (frame == 2) {
				request.set(controls::AnalogueGainMode, controls::AnalogueGainModeManual);
				request.set(controls::AnalogueGain, 8.0f);
			}
			if (frame == 3)
				request.set(NoiseReductionMode, NoiseReductionModeOff);
			if (frame >= 6) {
				request.set(controls::AwbEnable, false);
				request.set(controls::ColourTemperature, frame == 6 ? 3000 : 6500);
			}
			isp->queueRequest(frame, request);
			isp->computeParams(frame);
			if (!frame)
				CHECK(params->denoiseThreshold == s.low);
			if (frame == 2)
				CHECK(params->denoiseThreshold == s.high);
			if (frame >= 3)
				CHECK(!params->denoiseThreshold);
			*stats = {};
			stats->valid = frame == 0 || frame == 4;
			if (stats->valid) {
				// Final observation has saturation and no usable colour samples.
				stats->yHistogram[frame ? 63 : (dark ? 6 : 52)] = 1024;
				if (!frame) {
					stats->numPixels_ = 1024;
					stats->sum_ = { { 32 * 1024, 64 * 1024, 56 * 1024 } };
				}
			}
			output.clear();
			metadata.clear();
			isp->processStats(frame, 0, input);
			auto exp = output.get(exposure).value();
			auto code = output.get(gain).value();
			CHECK(exp >= s.exposureMin && exp <= s.exposureMax);
			CHECK(code >= s.unit && code <= s.gainMax);
			CHECK(metadata.get(controls::AwbEnable).value() == (frame < 6));
			auto wb = metadata.get(controls::ColourGains).value();
			auto ct = metadata.get(controls::ColourTemperature).value();
			CHECK(ct >= 3000 && ct <= 6500);
			CHECK(metadata.get(NoiseReductionMode).value() ==
			      (frame >= 3 ? NoiseReductionModeOff : NoiseReductionModeFast));
			auto matrix = metadata.get(controls::ColourCorrectionMatrix).value();
			CHECK(matrix[0] > 1.0f);
			for (unsigned int i = 0; i < 9; i += 3)
				CHECK(std::abs(matrix[i] + matrix[i + 1] + matrix[i + 2] - 1.0f) < 0.001f);
			if (frame == 0)
				initialRed = wb[0];
			if (frame == 1) {
				CHECK(wb[0] > initialRed && ct > 5000);
				CHECK(dark ? exp * code > before : exp * code < before);
			}
			if (frame >= 2)
				CHECK(code == 8 * s.unit);
			if (frame == 1)
				steadyRed = wb[0];
			if (frame > 1 && frame < 6)
				CHECK(wb[0] == steadyRed);
			if (frame == 6) {
				warmRed = wb[0];
				warmBlue = wb[1];
				CHECK(ct == 3000);
			}
			if (frame == 7)
				CHECK(ct == 6500 && wb[0] > warmRed && wb[1] < warmBlue);
			input = output;
		}
		isp->stop();
	}
	std::cout << s.name << " IPA PASS\n";
}

static void filter()
{
	for (unsigned int bytes : { 3, 4 }) {
		std::vector<uint8_t> src = { 100, 104, 100, 200, 200 };
		std::vector<uint8_t> line, out;
		for (auto sample : src) {
			line.insert(line.end(), { sample, 80, 120 });
			if (bytes == 4)
				line.push_back(255);
		}
		out.resize(line.size() + 8, 17);
		denoiseLine(out.data(), line.data(), src.size(), bytes, 0);
		CHECK(std::equal(line.begin(), line.end(), out.begin()));
		denoiseLine(out.data(), line.data(), src.size(), bytes, 5);
		line[bytes] = 102;
		CHECK(std::equal(line.begin(), line.end(), out.begin()));
		CHECK(std::all_of(out.end() - 8, out.end(), [](int v) { return v == 17; }));
	}
	std::cout << "RGB/RGBX noise, edge, bypass and padding PASS\n";
}

int main(int argc, char **argv)
try {
	CHECK(argc == 2);
	filter();
	for (const auto &s : sensors)
		run(s, argv[1]);
	return 0;
} catch (const std::exception &e) {
	std::cerr << "IPA replay failed at " << e.what() << '\n';
	return 1;
}
