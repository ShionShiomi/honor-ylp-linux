// SPDX-License-Identifier: LGPL-2.1-or-later
/* The adapter supplies the cubic root of PW channelVolumes, per channel. */
#include <stdlib.h>
#include "ladspa.h"

/* Below half travel, ease the square law without adding a gain floor.
 * x^2 (1-2x)^3 peaks at 20% and vanishes with its first two derivatives
 * at 50%. The denominator reaches 2.728 at the peak (8.72 dB down).
 * The slope stays positive since 1/g = 1/x^2 + 200 (1-2x)^3 decreases.
 */
static float media(float x)
{
	if (!(x > 0))
		return 0;
	if (x >= 1)
		return 1;

	const float square = x * x;
	if (x >= 0.5f)
		return square;
	const float t = 1.0f - 2.0f * x;
	return square / (1.0f + 200.0f * square * t * t * t);
}

struct channel {
	float *port[3];
};

static LADSPA_Handle create(const LADSPA_Descriptor *d, unsigned long rate)
{
	(void)d;
	(void)rate;
	return calloc(1, sizeof(struct channel));
}

static void connect_port(LADSPA_Handle h, unsigned long port, float *p)
{
	((struct channel *)h)->port[port] = p;
}

static void process(LADSPA_Handle h, unsigned long n)
{
	float **p = ((struct channel *)h)->port;
	float gain = media(*p[2]);

	for (unsigned long i = 0; i < n; i++)
		p[1][i] = gain ? p[0][i] * gain : 0;
}

static const LADSPA_Descriptor curve = {
	.UniqueID = 885017,
	.Label = "ylp_media",
	.Name = "YLP speaker media curve",
	.Maker = "YLP",
	.Copyright = "LGPL-2.1-or-later",
	.PortCount = 3,
	.PortDescriptors = (const LADSPA_PortDescriptor[]) {
		LADSPA_PORT_AUDIO | LADSPA_PORT_INPUT,
		LADSPA_PORT_AUDIO | LADSPA_PORT_OUTPUT,
		LADSPA_PORT_CONTROL | LADSPA_PORT_INPUT,
	},
	.PortNames = (const char *[]){"In", "Out", "Volume"},
	.PortRangeHints = (const LADSPA_PortRangeHint[]) {
		{}, {}, { LADSPA_HINT_BOUNDED_BELOW | LADSPA_HINT_BOUNDED_ABOVE |
			  LADSPA_HINT_DEFAULT_0, 0, 1 },
	},
	.instantiate = create,
	.connect_port = connect_port,
	.run = process,
	.cleanup = free,
};

const LADSPA_Descriptor *ladspa_descriptor(unsigned long i)
{
	return i ? 0 : &curve;
}
