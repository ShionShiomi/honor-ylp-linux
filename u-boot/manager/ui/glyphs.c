// SPDX-License-Identifier: GPL-2.0-only
/* Host only. Convert the pinned Inter 4.1 font into short runs of coverage
 * for the sizes actually used, without a font library on the target. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include FT_MULTIPLE_MASTERS_H

struct glyph {
	unsigned int offset;
	int left, top, width, height, advance;
};
static struct glyph atlas[3][95];
static unsigned int offset;

static void emit(int alpha, int count)
{
	if (!count)
		return;
	assert(offset < 65535);
	printf("%u,%s", ((count - 1) << 4) + alpha, ++offset % 24 ? " " : "\n");
}

static void raster(FT_Face face, int index, int size, int weight, const char *letters)
{
	FT_Fixed design[2] = { 14 << 16, weight << 16 };
	int c;

	assert(!FT_Set_Var_Design_Coordinates(face, 2, design));
	assert(!FT_Set_Pixel_Sizes(face, 0, size));
	for (c = 32; c < 127; c++) {
		FT_GlyphSlot g = face->glyph;
		const FT_Bitmap *b = &g->bitmap;
		struct glyph *d = &atlas[index][c - 32];
		unsigned int y, x;
		int last = 0, run = 0;

		if (letters && !strchr(letters, c))
			continue;
		assert(!FT_Load_Char(face, c, FT_LOAD_RENDER | FT_LOAD_NO_HINTING));
		assert(b->pixel_mode == FT_PIXEL_MODE_GRAY);
		*d = (struct glyph) { offset, g->bitmap_left, g->bitmap_top, b->width,
				      b->rows, (g->advance.x + 32) >> 6 };
		for (y = 0; y < b->rows; y++) {
			for (x = 0; x < b->width; x++) {
				int alpha = (b->buffer[y * b->pitch + x] + 8) / 17;

				if (last != alpha || run == 16) {
					emit(last, run);
					last = alpha;
					run = 0;
				}
				run++;
			}
		}
		emit(last, run);
	}
}

int main(int argc, char **argv)
{
	FT_Library library;
	FT_Face face;
	FT_MM_Var *axes;
	int i, c;

	assert(argc == 2);
	assert(!FT_Init_FreeType(&library));
	assert(!FT_New_Face(library, argv[1], 0, &face));
	assert(!FT_Get_MM_Var(face, &axes));
	assert(axes->num_axis == 2 && axes->axis[1].tag == FT_MAKE_TAG('w','g','h','t'));
	puts("/* Inter 4.1 coverage. Copyright (c) 2016 The Inter Project Authors. See Inter-OFL.txt. */");
	puts("static const unsigned char runs[] = {");
	raster(face, 0, 36, 455, NULL);
	raster(face, 1, 48, 560,
	       "Linux A B Default kernel Fastboot Rescue U-Boot Shell Reboot Power off");
	raster(face, 2, 68, 600, "YLP Linux");
	puts("\n};\nstatic const struct glyph atlas[3][95] = {");
	for (i = 0; i < 3; i++) {
		puts("{");
		for (c = 0; c < 95; c++) {
			struct glyph *d = &atlas[i][c];

			if (d->advance)
				printf("[%d] = {%u,%d,%d,%d,%d,%d},\n", c, d->offset,
				       d->left, d->top, d->width, d->height, d->advance);
		}
		puts("},");
	}
	puts("};");
	fprintf(stderr, "glyph coverage %u bytes\n", offset);
	FT_Done_MM_Var(library, axes);
	FT_Done_Face(face);
	FT_Done_FreeType(library);
	return ferror(stdout) != 0;
}
