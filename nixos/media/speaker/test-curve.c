// SPDX-License-Identifier: LGPL-2.1-or-later
/* Exercise the installed LADSPA interface without a playback device. */
#undef NDEBUG
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "ladspa.h"

static const LADSPA_Descriptor *plugin;

static float probe(LADSPA_Handle h, float x, int inplace)
{
	float src[] = { 1, -0.5f, 0 }, dst[3] = { NAN, NAN, NAN };
	float *out = inplace ? src : dst;
	plugin->connect_port(h, 0, src);
	plugin->connect_port(h, 1, out);
	plugin->connect_port(h, 2, &x);
	plugin->run(h, 3);
	assert(out[1] == -0.5f * out[0] && out[2] == 0);
	return out[0];
}

int main(void)
{
	plugin = ladspa_descriptor(0);
	assert(plugin && !ladspa_descriptor(1) && plugin->PortCount == 3);
	assert(!strcmp(plugin->Label, "ylp_media"));
	assert(!strcmp(plugin->PortNames[2], "Volume"));
	LADSPA_Handle h = plugin->instantiate(plugin, 48000);
	assert(h && probe(h, NAN, 0) == 0 && probe(h, -1, 1) == 0);
	assert(probe(h, 0, 0) == 0 && probe(h, 1.5f, 1) == 1);

	float previous = 0;
	for (int i = 1; i <= 65536; ++i) {
		float x = i / 65536.0f;
		float g = probe(h, x, i & 1);
		assert(g > previous && g <= x * x);
		if (x >= 0.5f)
			assert(g == x * x);
		previous = g;
	}
	double last = 0;
	for (int i = 6; i <= 48; i += 6) {
		double g = probe(h, i / 100.0f, 0);
		double step = last ? 20 * log10(g / last) : 0;
		printf("%d%% gain %.7f, %.2f dB\n", i, g, 20 * log10(g));
		assert(step < (i == 12 ? 8.5 : 6.0));
		last = g;
	}
	assert(fabs(probe(h, 0.10f, 0) - 0.01 / 2.024) < 1e-8);
	assert(fabs(probe(h, 0.20f, 1) - 0.04 / 2.728) < 1e-8);
	plugin->cleanup(h);
	puts("PASS all 65537 positions, mute, unity, in-place and low-volume steps");
	return 0;
}
