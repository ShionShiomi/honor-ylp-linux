// SPDX-License-Identifier: GPL-2.0-only
/* Host only. All MMIO, CPU time and PSCI accesses terminate in this file. */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

#define BM_BOARD_MODEL
static unsigned int readl(const void *addr);
static void writel(unsigned int data, void *addr);
static void udelay(unsigned int us);
static void mdelay(unsigned int ms) { udelay(1000 * ms); }
static unsigned long ticks(void);
static unsigned long frequency(void);
static int check_windows(void);
static int psci_once(int off);
#include "board/board.c"
#include "volume/manifest.h"

static struct {
	unsigned int ids[6], owners[6], ctl, up, pon, pmic, enabled;
	unsigned int error, cmd, data, last, reason, wrong, readbacks, writes;
	unsigned int pets, calls, off;
	unsigned long now;
} hw;

static void reset(void)
{
	memset(&keys, 0, sizeof(keys));
	memset(&hw, 0, sizeof(hw));
	hw.ids[0] = 0x13; /* Same PPID, remote writer. Prefer local APID 3. */
	hw.owners[0] = 1;
	hw.ids[1] = 0x01;
	hw.ids[2] = 0x15;
	hw.ids[3] = 0x13;
	hw.ids[4] = 0x71;
	hw.ctl = 3;
	hw.enabled = 0x80;
	hw.pmic = 0x5c;
}

static void udelay(unsigned int us) { hw.now += us; }
static unsigned long ticks(void) { return hw.now; }
static unsigned long frequency(void) { return 1000000; }
static int check_windows(void) { return 0; }

static int psci_once(int off)
{
	assert(!hw.calls++);
	hw.off = off;
	return -EIO; /* Returning from SMC is always fatal. */
}

static unsigned int readl(const void *addr)
{
	unsigned long p = (unsigned long)addr;

	if (p == ARB_BASE)
		return 0x80050000;
	if (p == ARB_BASE + 4)
		return 5;
	if (p >= MAP_BASE && p < MAP_BASE + 20)
		return hw.ids[(p - MAP_BASE) / 4];
	if (p >= OWNER_BASE && p < OWNER_BASE + 20)
		return hw.owners[(p - OWNER_BASE) / 4];
	if (p == UP_CTL)
		return hw.ctl;
	if (p == UP_CTL + 4)
		return !hw.up;
	assert(p == hw.last + 8 || p == hw.last + 0x18);
	if (p == hw.last + 8)
		return hw.error == 2 ? 0 : hw.error | 1;
	assert(hw.last >= OBS_BASE && hw.last < OBS_BASE + 0x20 * 5);
	switch (((hw.last - OBS_BASE) / 0x20 << 8) | hw.cmd) {
	case 0x104: return 0x51;
	case 0x105: return hw.pmic;
	case 0x103: return 2;
	case 0x102: return 0;
	case 0x246: return hw.enabled;
	case 0x310: return hw.pon;
	case 0x444: return 4;
	case 0x448:
		hw.readbacks++;
		if (hw.readbacks == hw.wrong)
			return hw.reason ^ 1;
		return hw.reason;
	}
	assert(0);
	return 0;
}

static void writel(unsigned int data, void *addr)
{
	unsigned long p = (unsigned long)addr;

	if (p >= OBS_BASE && p < OBS_BASE + 0x20 * 5) {
		assert(!(p & 31) && (data & ~0xff0U) == 0x08000000);
		hw.last = p;
		hw.cmd = (data >> 4) & 255;
		return;
	}
	assert(p >= RW_BASE && p < RW_BASE + 0x200 * 5);
	if (p & 0x10) {
		assert((p & 0x1ff) == 0x10);
		hw.data = data;
		return;
	}
	hw.last = p;
	if (p == RW_BASE + 0x200 * 2) {
		assert(data == 0x470 && hw.data == 0x80);
		hw.pets++;
	} else {
		assert(p == RW_BASE + 0x200 * 4 && data == 0x480);
		assert(hw.data == (hw.reason | 4));
		hw.reason = hw.data;
		hw.writes++;
	}
}

static void hold(unsigned int up, unsigned int pon, int expected)
{
	int i;

	hw.up = up;
	hw.pon = pon;
	for (i = 0; i < 5; i++)
		assert(bm_poll() == (i == 4 ? expected : BM_NONE));
}

static void test_keys(void)
{
	reset();
	hold(0, 128, BM_NONE); /* A boot-time press must not arm Power. */
	hold(0, 0, BM_NONE);
	hold(1, 0, BM_UP);
	hold(1, 0, BM_NONE);
	hold(0, 128, BM_NONE);
	hold(0, 0, BM_NONE);
	hold(0, 64, BM_DOWN);
	hold(0, 0, BM_NONE);
	hold(0, 128, BM_NONE);
	hold(0, 128, BM_NONE);
	hold(0, 0, BM_OK);
	hold(0, 128, BM_NONE);
	hold(1, 128, BM_NONE);
	hold(0, 0, BM_NONE);
	hw.pon = 128; /* bounce */
	assert(!bm_poll());
	hold(0, 0, BM_NONE);
	hw.ctl = 0x203; /* configured output: never use as a volume key */
	hold(1, 0, BM_NONE);
	hold(0, 64, BM_DOWN);
	assert(!hw.pets && !hw.writes && !hw.calls);
	reset();
	hold(1, 0, BM_UP); /* Volume may enter menu even when already held. */
	reset();
	hw.error = 4;
	assert(bm_poll() == -EIO && bm_poll() == -EPERM);
	reset();
	hw.error = 2;
	assert(bm_poll() == -ETIMEDOUT && hw.now == 6000);
}

static void test_watchdog(void)
{
	reset();
	assert(!bm_interactive() && !bm_interactive() && hw.pets == 1);
	for (int i = 0; i < 36000; i++)
		assert(!bm_poll());
	assert(hw.pets == 181 && !hw.writes && !hw.calls);
	hw.owners[2] = 1;
	hw.now += frequency();
	assert(bm_poll() == -EPERM && hw.pets == 181);
	reset();
	hw.enabled = 0;
	assert(bm_interactive() == -ENODEV && !hw.pets);
	reset();
	hw.pmic = 0x56;
	assert(bm_interactive() == -ENODEV && !hw.pets);
}

static void test_power(void)
{
	for (int action = BM_REBOOT; action <= BM_OFF; action++) {
		reset();
		assert(bm_power(action) == -EPERM);
		assert(!bm_interactive());
		assert(bm_power(action) == -EIO && hw.calls == 1);
		assert(hw.off == (action == BM_OFF) && !hw.writes && !hw.readbacks);
		assert(bm_power(action) == -EPERM && bm_poll() == -EPERM);
	}
	for (int bit = 0; bit < 2; bit++) {
		reset();
		hw.reason = bit;
		assert(!bm_interactive() && bm_power(BM_FASTBOOT) == -EIO);
		assert(hw.writes == 1 && hw.readbacks == 5 && hw.reason == 4U + bit);
		assert(!hw.off && hw.calls == 1 && bm_power(BM_FASTBOOT) == -EPERM);
	}
	for (int mismatch = 2; mismatch <= 5; mismatch++) {
		reset();
		hw.wrong = mismatch;
		assert(!bm_interactive() && bm_power(BM_FASTBOOT) < 0);
		assert(!hw.calls && hw.writes == (mismatch == 5));
		assert(bm_power(BM_FASTBOOT) == -EPERM);
	}
	reset();
	hw.reason = 4;
	assert(!bm_interactive() && bm_power(BM_FASTBOOT) == -EBUSY);
	assert(!hw.calls && !hw.writes);
	reset();
	hw.owners[4] = 1;
	assert(!bm_interactive() && bm_power(BM_FASTBOOT) == -EPERM);
	assert(!hw.calls && !hw.writes);
	reset();
	assert(!bm_interactive());
	hw.ids[4] = 0x72;
	assert(bm_power(BM_FASTBOOT) == -ENODEV && !hw.calls && !hw.writes);
}

static void test_manifest(void)
{
	static const char commit[] = "0123456789abcdef0123456789abcdef01234567";
	static const struct {
		const char *field;
		char replacement;
	} bad[] = {
		{ "1\nrelease=", '2' },    /* Unsupported version */
		{ "7.4-ylp", '/' },       /* Invalid release */
		{ "4-02-29", '3' },       /* Non-leap year */
		{ commit, 'g' },          /* Non-hex commit */
		{ "board.dtb=", 'B' },    /* Wrong payload name */
		{ "d4\n", 'G' },           /* Error in the final digest */
	};
	char buf[YLP_MANIFEST_MAX + 1];
	struct ylp_manifest info, saved;
	int len = snprintf(buf, sizeof(buf),
		"YLP-MANIFEST-1\nrelease=7.4-ylp\nbuilt=2024-02-29T12:34:56Z\n"
		"commit=%s\nsystem=%064x\nImage=%064x\nboard.dtb=%064x\n"
		"initramfs.cpio.gz=%064x\ncmdline=%064x\n",
		commit, 0xef, 0xa1, 0xb2, 0xc3, 0xd4);

	assert(len > 0 && len <= YLP_MANIFEST_MAX);
	assert(!ylp_manifest_parse(buf, len, &info));
	assert(!strcmp(info.release, "7.4-ylp"));
	assert(!strcmp(info.built, "2024-02-29T12:34:56Z"));
	assert(!strcmp(info.commit, commit));
	assert(!strcmp(info.system + 62, "ef"));
	for (int i = 0; i < 4; i++)
		assert(info.sha256[i][31] == 0xa1 + 0x11 * i);

	/* A failed parse must not publish partial metadata to the caller. */
	memset(&saved, 0x5a, sizeof(saved));
	info = saved;
	assert(ylp_manifest_parse(buf, 0, &info));
	assert(ylp_manifest_parse(buf, len - 1, &info));
	assert(ylp_manifest_parse(buf, len + 1, &info));
	assert(ylp_manifest_parse(buf, sizeof(buf), &info));
	assert(!memcmp(&info, &saved, sizeof(info)));
	for (size_t i = 0; i < sizeof(bad) / sizeof(bad[0]); i++) {
		char *at = strstr(buf, bad[i].field);

		assert(at);
		*at = bad[i].replacement;
		assert(ylp_manifest_parse(buf, len, &info));
		assert(!memcmp(&info, &saved, sizeof(info)));
		*at = bad[i].field[0];
	}
	puts("PASS YLP manifest: metadata, ordered digests and malformed inputs");
}

int main(void)
{
	test_manifest();
	test_keys();
	test_watchdog();
	test_power();
	puts("PASS YLP key debounce, PMK 180 s, SDAM guards and one-shot PSCI (model)");
}
