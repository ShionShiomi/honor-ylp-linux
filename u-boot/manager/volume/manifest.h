// SPDX-License-Identifier: GPL-2.0-only
/* Shared by the ARMd loader and the host replay. No allocation or libc. */
#ifndef YLP_MANIFEST_H
#define YLP_MANIFEST_H

#define YLP_MANIFEST_MAX 768
#define YLP_MANIFEST_PATH "/ylp.manifest"

struct ylp_manifest {
	char release[65];
	char built[21];
	char commit[41];
	char system[97];
	unsigned char sha256[4][32];
};

static inline int ylp_field(const char **src, const char *end, const char *key,
			    char *dst, unsigned int cap)
{
	const char *p = *src;
	unsigned int n = 0;

	while (*key)
		if (p == end || *p++ != *key++)
			return -1;
	while (p != end && *p != '\n') {
		if (*p < '!' || *p > '~' || n + 1 >= cap)
			return -1;
		dst[n++] = *p++;
	}
	if (p == end)
		return -1;
	dst[n] = 0;
	*src = p + 1;

	return n;
}

static inline int ylp_hex(char ch)
{
	if (ch >= '0' && ch <= '9')
		return ch - '0';
	if (ch >= 'a' && ch <= 'f')
		return ch - 'a' + 10;
	return -1;
}

static inline int ylp_date_valid(const char *s)
{
	static const char fmt[] = "####-##-##T##:##:##Z";
	static const int days[] = { 0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
	int fields[6] = { 0 };
	int i, n = 0, y, m, leap;

	for (i = 0; fmt[i]; i++) {
		if (fmt[i] == '#') {
			if (s[i] < '0' || s[i] > '9')
				return 0;
			fields[n] = fields[n] * 10 + (s[i] - '0');
		} else if (s[i] == fmt[i]) {
			n++;
		} else {
			return 0;
		}
	}
	y = fields[0];
	m = fields[1];
	leap = y % 4 == 0 && (y % 100 != 0 || y % 400 == 0);
	return y && m >= 1 && m <= 12 && fields[2] >= 1 &&
	       fields[2] <= days[m] + (m == 2 && leap) &&
	       fields[3] < 24 && fields[4] < 60 && fields[5] < 60;
}

/* The caller distinguishes an absent file from all read and parse failures. */
static inline int ylp_manifest_parse(const char *buf, unsigned int len,
				     struct ylp_manifest *out)
{
	static const char *const keys[] = {
		"Image=", "board.dtb=", "initramfs.cpio.gz=", "cmdline="
	};
	struct ylp_manifest parsed = { 0 };
	const char *p = buf, *end;
	char hex[65];
	int i, j, n;

	if (!buf || !out || !len || len > YLP_MANIFEST_MAX)
		return -1;
	end = p + len;
	if (ylp_field(&p, end, "YLP-MANIFEST-1", hex, 1))
		return -1;
	n = ylp_field(&p, end, "release=", parsed.release, sizeof(parsed.release));
	if (n <= 0 || parsed.release[0] < '0' || parsed.release[0] > '9')
		return -1;
	for (i = 0; i < n; i++) {
		char c = parsed.release[i];

		if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') ||
		      (c >= 'a' && c <= 'z') || c == '.' || c == '-' ||
		      c == '+' || c == '_'))
			return -1;
	}
	if (ylp_field(&p, end, "built=", parsed.built, sizeof(parsed.built)) != 20 ||
	    !ylp_date_valid(parsed.built) ||
	    ylp_field(&p, end, "commit=", parsed.commit, sizeof(parsed.commit)) != 40 ||
	    ylp_field(&p, end, "system=", parsed.system, sizeof(parsed.system)) != 64)
		return -1;
	for (i = 0; i < 40; i++)
		if (ylp_hex(parsed.commit[i]) < 0)
			return -1;
	for (i = 0; i < 64; i++)
		if (ylp_hex(parsed.system[i]) < 0)
			return -1;
	for (i = 0; i < 4; i++) {
		if (ylp_field(&p, end, keys[i], hex, sizeof(hex)) != 64)
			return -1;
		for (j = 0; j < 32; j++) {
			int hi = ylp_hex(hex[2 * j]);
			int lo = ylp_hex(hex[2 * j + 1]);

			if (hi < 0 || lo < 0)
				return -1;
			parsed.sha256[i][j] = (hi << 4) | lo;
		}
	}
	if (p != end)
		return -1;
	*out = parsed;
	return 0;
}

#endif
