// SPDX-License-Identifier: GPL-2.0-only
/* Host framebuffer. An optional output shows one manifest and one legacy volume. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "ui/art.h"
#include "ui/ui.h"

static unsigned int fb[YLP_W * YLP_H], reference[YLP_W * YLP_H];

static int preview(const char *path)
{
	unsigned char row[3 * YLP_W];
	FILE *out = fopen(path, "wbx");

	if (!out)
		return -1;
	fprintf(out, "P6\n%d %d\n255\n", YLP_W, YLP_H);
	for (int y = 0; y < YLP_H; y++) {
		for (int x = 0; x < YLP_W; x++) {
			unsigned int pixel = fb[y * YLP_W + x];

			row[3 * x] = pixel >> 16;
			row[3 * x + 1] = pixel >> 8;
			row[3 * x + 2] = pixel;
		}
		if (fwrite(row, 1, sizeof(row), out) != sizeof(row)) {
			fclose(out);
			return -1;
		}
	}
	return fclose(out);
}

int main(int argc, char **argv)
{
	struct ylp_ui_menu view = {
		.kernel[0] = { "7.4.0-ylp-dailyuse", "5e924399eb31610b1fd94aea4043543c5c6fd8a8",
			       "2026-12-24T09:00:00Z", NULL },
		.status = "Select Linux A or B to boot once",
	};
	const char *hint = "Linux A in 1s   /   Volume for menu";

	ylp_ui_logo(fb, "Linux A in 3s   /   Volume for menu");
	ylp_ui_hint(fb, hint);
	ylp_ui_logo(reference, hint);
	assert(!memcmp(fb, reference, sizeof(fb)));
	ylp_ui_hint(fb, NULL);
	ylp_ui_logo(reference, NULL);
	assert(!memcmp(fb, reference, sizeof(fb)));

	ylp_ui_draw(fb, &view);
	if (argc == 2 && preview(argv[1])) {
		perror(argv[1]);
		return 1;
	}
	for (int i = 1; i <= 8; i++) {
		view.selected = i % 8;
		view.status = i & 1 ? NULL : "Power again to confirm. Volume cancels";
		ylp_ui_update(fb, &view);
		ylp_ui_draw(reference, &view);
		assert(!memcmp(fb, reference, sizeof(fb)));
	}
	puts("PASS YLP countdown, static handoff and incremental menu redraws");
}
