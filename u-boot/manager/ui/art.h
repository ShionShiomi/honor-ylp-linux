/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef YLP_ART_H
#define YLP_ART_H

#define YLP_W 3200
#define YLP_H 2136
#define YLP_CX 1600
#define YLP_CY 938
#define YLP_FRAMES 60

/* 256 = opaque. All operations use XRGB8888. No scanout reads for drawing. */
static inline unsigned int mix(unsigned int bg, unsigned int fg, unsigned int a)
{
	unsigned int b = 256 - a;

	return ((((bg & 0xff00ff) * b + (fg & 0xff00ff) * a) >> 8) & 0xff00ff)
		| ((((bg & 0xff00) * b + (fg & 0xff00) * a) >> 8) & 0xff00);
}

static inline int limit(int v)
{
	return v < 0 ? 0 : v > 256 ? 256 : v;
}

/* Soft edge over one pixel. Distances in 1/16 px. */
static inline int edge(int x, int y, int r)
{
	return limit(128 + (r * r - x * x - y * y) * 8 / r);
}

/* 3:4 arms, a detached left wing and a continuous right arm + stem. */
static inline unsigned int blade(int x, int y, int s, int frame)
{
	int v = y;
	int t = (3 * x - 4 * v + 2) / 5;
	int d = limit((v * 2 + s) * 128 / s);
	int top = s * 5 / 4;
	int low = s * 3 / 5;
	int stem = s * 3 / 4;
	int radius = s / 5;
	int a, b, left, brightness;
	unsigned int shade;

	t = t < 0 ? 0 : t > top ? top : t;
	a = edge(x - 3 * t / 5, v + 4 * t / 5, radius);
	b = edge(x, v < 0 ? v : v > stem ? v - stem : 0, radius);
	t = (-3 * x - 4 * v + 2) / 5;
	t = t < low ? low : t > top ? top : t;
	left = edge(x + 3 * t / 5, v + 4 * t / 5, radius);
	if (left)
		a = left;
	if (!(a | b))
		return 0;
	shade = mix(left ? 0xc2fff0 : 0x48efd3, 0x518aff, d);
	/* The light crosses both arms and travels down the stem. */
	brightness = (v * 128 / s) - (frame * 9 - 235);
	brightness = limit(256 - brightness * brightness / 25);
	shade = mix(shade, 0xf2fffe, brightness * 3 / 4);
	return mix(0, shade, a > b ? a : b);
}

static inline void draw_mark(volatile unsigned int *fb, int cx, int cy,
			     int size, int frame)
{
	int x, y;

	for (y = -(size * 5 / 4); y <= size; y++)
		for (x = -size; x <= size; x++)
			fb[(cy + y) * YLP_W + cx + x] =
				blade(x * 16, y * 16, size * 16, frame);
}
#endif
