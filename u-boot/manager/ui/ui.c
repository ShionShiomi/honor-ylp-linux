// SPDX-License-Identifier: GPL-2.0-only
/* This translation unit is shared by U-Boot and the host preview. */
#include "ui.h"
#include "art.h"

#define INK      0xf4f7fa
#define STEEL    0xa7b1c0
#define AQUA     0x79eed5
#define RED      0xffab99
#define FOCUS    0x102925
#define DIVIDER  0x252b30
#define LEFT     728
#define RIGHT    (YLP_W - LEFT)

struct glyph {
	unsigned short offset;
	signed char left, top;
	unsigned char width, height, advance;
};
#include "font.h"

typedef volatile unsigned int *surface;

static void rect(surface fb, int x, int y, int w, int h, unsigned int color)
{
	int i, j;

	for (j = y; j < y + h; j++)
		for (i = x; i < x + w; i++)
			fb[j * YLP_W + i] = color;
}

/* All rectangles have a black backdrop. Only smooth the corners. */
static void rounded(surface fb, int x, int y, int w, int h, int r, unsigned int color)
{
	int i, j;

	rect(fb, x + r, y, w - 2 * r, h, color);
	rect(fb, x, y + r, r, h - 2 * r, color);
	rect(fb, x + w - r, y + r, r, h - 2 * r, color);
	for (j = 0; j < r; j++)
		for (i = 0; i < r; i++) {
			int a = edge(16 * (r - i) - 8, 16 * (r - j) - 8, r * 16);
			unsigned int c = mix(0, color, a);

			fb[(y + j) * YLP_W + x + i] = c;
			fb[(y + h - 1 - j) * YLP_W + x + i] = c;
			fb[(y + j) * YLP_W + x + w - 1 - i] = c;
			fb[(y + h - 1 - j) * YLP_W + x + w - 1 - i] = c;
		}
}

static const struct glyph *lookup(int font, unsigned char c)
{
	return &atlas[font][(c >= 32 && c < 127 ? c : '?') - 32];
}

/* Data strings use the small complete ASCII face. The two display subsets
 * contain only the fixed labels below. Leave room for an ellipsis. */
static int width(int font, const char *s)
{
	int w = 0;

	while (*s)
		w += lookup(font, *s++)->advance;
	return w;
}

static int text(surface fb, int x, int baseline, int end, int font, const char *s,
		unsigned int color, unsigned int bg)
{
	int dots = width(0, "...");
	int trim = width(font, s) > end - x;

	while (*s) {
		const struct glyph *g = lookup(font, *s++);
		const unsigned char *p = runs + g->offset;
		int count = 0, a = 0, i, j;

		if (trim && x + g->advance + dots > end) {
			if (x + dots <= end)
				return text(fb, x, baseline, end, 0, "...", color, bg);
			break;
		}
		for (j = 0; j < g->height; j++) {
			int n = (baseline - g->top + j) * YLP_W + x + g->left;

			for (i = 0; i < g->width; i++) {
				if (!count) {
					count = 1 + (*p >> 4);
					a = (*p++ & 15) * 256 / 15;
				}
				if (a)
					fb[n + i] = mix(bg, color, a);
				count--;
			}
		}
		x += g->advance;
	}
	return x;
}

static void centered(surface fb, int y, int font, const char *s, unsigned int color)
{
	int x = (YLP_W - width(font, s)) / 2;

	text(fb, x > 160 ? x : 160, y, YLP_W - 160, font, s, color, 0);
}

void ylp_ui_hint(volatile unsigned int *fb, const char *hint)
{
	rect(fb, 140, 1880, YLP_W - 280, 72, 0);
	if (hint)
		centered(fb, 1930, 0, hint, STEEL);
}

void ylp_ui_logo(volatile unsigned int *fb, const char *hint)
{
	rect(fb, 0, 0, YLP_W, YLP_H, 0);
	draw_mark(fb, YLP_CX, YLP_CY, 152, 0);
	centered(fb, 1210, 2, "YLP Linux", INK);
	if (hint)
		centered(fb, 1930, 0, hint, STEEL);
}

/* Line artwork on a 48 px grid. Round caps and joins, no framebuffer reads. */
struct stroke {
	signed char x, y, u, v;
};

static const struct stroke icons[][12] = {
	/* Linux volume */
	{{-16,-18,16,-18},{16,-18,20,0},{20,0,20,16},{20,16,-20,16},
	 {-20,16,-20,0},{-20,0,-16,-18},{-20,0,20,0},{10,8,11,8}},
	/* Check */
	{{-16,0,-4,12},{-4,12,18,-13}},
	/* Bootloader */
	{{-18,13,-5,0},{-5,0,-18,-13},{3,13,16,0},{16,0,3,-13}},
	/* Rescue */
	{{-6,-19,6,-19},{6,-19,6,-6},{6,-6,19,-6},{19,-6,19,6},
	 {19,6,6,6},{6,6,6,19},{6,19,-6,19},{-6,19,-6,6},
	 {-6,6,-19,6},{-19,6,-19,-6},{-19,-6,-6,-6},{-6,-6,-6,-19}},
	/* Shell */
	{{-17,13,-4,0},{-4,0,-17,-13},{4,13,18,13}},
	/* Restart arrowhead */
	{{-17,-18,-17,-7},{-17,-7,-6,-7}},
	/* Power */
	{{0,-20,0,-1}},
};

static void icon(surface fb, int cx, int cy, int row, unsigned int color, unsigned int bg)
{
	const struct stroke *strokes = icons[row ? row - 1 : 0];
	int x, y;

	for (y = -24; y <= 24; y++)
		for (x = -24; x <= 24; x++) {
			int i, a = 0;

			if ((row == 6 && (x >= 0 || y < -6 || y > 2)) ||
			    (row == 7 && (y >= 0 || x < -8 || x > 8)))
				a = edge(x * 16, y * 16, 316) - edge(x * 16, y * 16, 252);
			for (i = 0; i < 12; i++) {
				const struct stroke *s = &strokes[i];
				int u = s->u - s->x, v = s->v - s->y;
				int len = u * u + v * v;
				int dx = x - s->x, dy = y - s->y;
				int t, b;

				if (!len)
					break;
				t = limit((u * dx + v * dy) * 256 / len);
				b = edge(dx * 16 - t * u / 16, dy * 16 - t * v / 16, 32);
				if (b > a)
					a = b;
			}
			if (a)
				fb[(cy + y) * YLP_W + cx + x] = mix(bg, color, a);
		}
}

static void details(surface fb, int y, unsigned int bg, const struct ylp_ui_kernel *k)
{
	const char *release = k->release;
	const char *time = k->built;
	const char *message = k->error;
	char commit[13], date[24];
	int i, x, w;

	if (!message && (!release || !*release || !time || !k->commit))
		message = "Version unknown";
	if (message) {
		text(fb, LEFT + 150, y, RIGHT - 54, 0, message, k->error ? RED : STEEL, bg);
		return;
	}
	for (i = 0; i < 12 && k->commit[i]; i++)
		commit[i] = k->commit[i];
	commit[i] = 0;
	for (i = 0; i < 19 && time[i] && time[i] != 'Z'; i++)
		date[i] = time[i] == 'T' ? ' ' : time[i];
	date[i] = 0;
	if (i > 10) {
		date[i++] = ' ';
		date[i++] = 'U';
		date[i++] = 'T';
		date[i++] = 'C';
		date[i] = 0;
	}
	x = LEFT + 150;
	w = RIGHT - 54 - width(0, date) - width(0, commit) - 124;
	x = text(fb, x, y, w, 0, release, STEEL, bg);
	rect(fb, x + 30, y - 26, 2, 27, 0x4c595c);
	x = text(fb, x + 62, y, RIGHT - 54, 0, commit, STEEL, bg);
	rect(fb, x + 30, y - 26, 2, 27, 0x4c595c);
	text(fb, x + 62, y, RIGHT - 54, 0, date, STEEL, bg);
}

static void item(surface fb, const struct ylp_ui_menu *m, unsigned int row)
{
	static const char *const labels[] = {
		"Linux A", "Linux B", "Default kernel", "Fastboot",
		"Rescue", "U-Boot Shell", "Reboot", "Power off"
	};
	unsigned int active = row == m->selected;
	unsigned int bg = active ? FOCUS : 0;
	unsigned int fg = active ? AQUA : INK;
	int y = row < 2 ? 532 + row * 183 : 902 + (row - 2) * 128;
	int h = row < 2 ? 170 : 118;
	const char *tag = 0;

	rounded(fb, LEFT, y - h / 2, RIGHT - LEFT, h, 30, bg);
	icon(fb, LEFT + 78, y, row, active ? AQUA : STEEL, bg);
	text(fb, LEFT + 150, y + (row < 2 ? -7 : 17), RIGHT, 1, labels[row], fg, bg);
	if (row < 2) {
		details(fb, y + 48, bg, &m->kernel[row]);
		if (row == m->preferred)
			tag = "DEFAULT";
	} else if (row == 2) {
		tag = m->preferred ? "Linux B" : "Linux A";
	}
	if (tag)
		text(fb, RIGHT - 54 - width(0, tag), y + (row < 2 ? -10 : 12),
		     RIGHT - 54, 0, tag, row < 2 ? AQUA : STEEL, bg);
}

static unsigned int selected;

void ylp_ui_update(volatile unsigned int *fb, const struct ylp_ui_menu *m)
{
	if (selected != m->selected) {
		if (selected < 8)
			item(fb, m, selected);
		if (m->selected < 8)
			item(fb, m, m->selected);
		selected = m->selected;
	}
	rect(fb, 140, 1700, YLP_W - 280, 72, 0);
	if (m->status)
		centered(fb, 1750, 0, m->status, INK);
}

void ylp_ui_draw(volatile unsigned int *fb, const struct ylp_ui_menu *m)
{
	const char *title = "Boot manager";
	unsigned int i;

	rect(fb, 0, 0, YLP_W, YLP_H, 0);
	draw_mark(fb, LEFT + 78, 321, 53, 0);
	text(fb, LEFT + 150, 342, RIGHT, 2, "YLP Linux", INK, 0);
	text(fb, RIGHT - 54 - width(0, title), 333, RIGHT, 0, title, STEEL, 0);
	rect(fb, LEFT + 52, 822, RIGHT - LEFT - 104, 2, DIVIDER);
	for (i = 0; i < 8; i++)
		item(fb, m, i);
	selected = m->selected;
	rect(fb, LEFT + 52, 1652, RIGHT - LEFT - 104, 2, DIVIDER);
	if (m->status)
		centered(fb, 1750, 0, m->status, INK);
	centered(fb, 1840, 0, m->hint ? m->hint : "Volume +/-   Move          Power   Select", STEEL);
}
