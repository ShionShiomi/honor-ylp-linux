/* SPDX-License-Identifier: LGPL-2.1-or-later */
#include "ylp_af.h"

#include <cassert>
#include <iostream>
#include <vector>

using namespace libcamera;

int main()
{
	using namespace libcamera::controls;
	ControlInfoMap info({ { &AeEnable, ControlInfo(false, true, true) } }, controls::controls);
	YlpAf::advertise(info);
	assert(info.count(AeEnable.id()));
	const auto &values = info.at(AfMode.id()).values();
	assert(values.size() == 2 && values[0].get<int32_t>() == AfModeAuto &&
	       values[1].get<int32_t>() == AfModeContinuous);
	assert(info.at(AfMode.id()).def().get<int32_t>() == AfModeContinuous);
	assert(!info.count(LensPosition.id()));
	ControlList initial(info), request(info), metadata(controls::controls);
	YlpAf af;
	std::vector<int> positions;
	int current = -1, subject = 400, frames = 0, reads = 0;
	auto move = [&](int dac) {
		assert(dac >= 50 && dac <= 650);
		positions.push_back(current = dac);
		return true;
	};
	auto measure = [&] {
		++reads;
		return 1.0 / (1 + std::abs(subject - current));
	};
	auto tick = [&] {
		++frames;
		metadata.clear();
		assert(af.frame(request, metadata, measure, move));
		request.clear();
		return metadata.get(AfState).value();
	};
	af.start(50, 650, 4, nullptr);
	assert(tick() == AfStateScanning && current == 50);
	for (int i = 0; i < 5; ++i)
		assert(tick() == AfStateScanning && reads == 0);
	request.set(AfPause, AfPauseImmediate);
	assert(tick() == AfStateScanning && metadata.get(AfPauseState) == AfPauseStatePaused);
	assert(tick() == AfStateScanning && reads == 0);
	request.set(AfPause, AfPauseResume);
	tick();
	request.set(AfPause, AfPauseDeferred);
	assert(tick() == AfStateScanning && metadata.get(AfPauseState) == AfPauseStatePausing);
	while (tick() == AfStateScanning)
		assert(frames < 90);
	assert(metadata.get(AfState) == AfStateFocused && current == 400);
	assert(metadata.get(AfPauseState) == AfPauseStatePaused);
	assert(positions.size() == 10 && reads == 10);
	request.set(AfPause, AfPauseResume);
	for (int i = 0; i < 120; ++i)
		assert(tick() == AfStateFocused && positions.size() == 10);
	subject = 150;
	for (int i = 0; i < 100; ++i)
		tick();
	assert(current == 150 && metadata.get(AfState) == AfStateFocused);
	af.resume();
	assert(tick() == AfStateScanning && current == 50);

	initial.set(AfMode, AfModeAuto);
	af.start(50, 650, 4, &initial);
	positions.clear();
	assert(tick() == AfStateIdle && positions.empty());
	request.set(AfTrigger, AfTriggerStart);
	assert(tick() == AfStateScanning);
	request.set(AfTrigger, AfTriggerCancel);
	assert(tick() == AfStateIdle && positions.size() == 1);
	af.resume();
	assert(tick() == AfStateIdle && positions.size() == 1);

	/* The sequence after the three opening samples in camera-22286960
	 * selected the first intermediate point. The DACs here are synthetic. */
	constexpr std::array<double, 8> replay{
		0.00327053, 0.00305543, 0.00262774, 0.00259136, 0.00258475,
		0.00257545, 0.0025841, 0.00369015
	};
	positions.clear();
	unsigned int n = 0;
	af.start(50, 650, 4, nullptr);
	for (int i = 0; i < 50; ++i)
		assert(af.frame(request, metadata, [&] { return replay.at(n++); }, move));
	assert(n == 8 && positions.size() == 9 && current == 100);
	assert(metadata.get(AfState) == AfStateScanning);

	af.start(50, 51, 4, nullptr);
	positions.clear();
	for (int i = 0; i < 100; ++i)
		assert(af.frame(request, metadata, [] { return 0.0; }, move));
	assert(metadata.get(AfState) == AfStateFailed && positions.size() == 3);
	unsigned int attempts = 0;
	auto fail = [&](int) { ++attempts; return false; };
	af.start(50, 650, 4, nullptr);
	assert(!af.frame(request, metadata, measure, fail));
	af.resume();
	for (int i = 0; i < 100; ++i)
		assert(af.frame(request, metadata, measure, fail));
	assert(metadata.get(AfState) == AfStateFailed && attempts == 1);

	std::vector<uint8_t> raw(3120 * 5264);
	assert(YlpAf::contrast(raw, 5264) == 0 && YlpAf::contrast(raw, 5259) < 0);
	for (int y = 0; y < 3120; ++y) {
		raw[y * 5264 + 5263] = 255;
		raw[y * 5264 + 500 * 5 + 4] = 255;
	}
	assert(YlpAf::contrast(raw, 5264) == 0);
	raw[1100 * 5264 + 500 * 5] = 120;
	assert(YlpAf::contrast(raw, 5264) > 0);
	raw.pop_back();
	assert(YlpAf::contrast(raw, 5264) < 0);
	std::cout << "GT9772 AF control, travel, transitions, scene change, errors and RAW10P passed\n";
}
