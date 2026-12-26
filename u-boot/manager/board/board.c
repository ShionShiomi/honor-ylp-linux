// SPDX-License-Identifier: GPL-2.0-only
/* YLP-W00 VB, in the single-CPU EL1 path after ylp_board_read's claim.
 * Reuse ylp_power.c's EE0 observer contract. U-Boot's generic spmi-msm
 * tops out at v7, with a different map, channel stride and command length.
 */
#include "board.h"
#ifndef BM_BOARD_MODEL
#include <asm/io.h>
#include <asm/psci.h>
#include <asm/ptrace.h>
#include <asm/system.h>
#include <dm.h>
#include <dm/ofnode.h>
#include <linux/delay.h>
#include <linux/errno.h>
#endif

#define ARB_BASE    0x0c400000UL
#define MAP_BASE    0x0c403000UL
#define OWNER_BASE  0x0c42a000UL
#define OBS_BASE    0x0c4c0000UL
#define RW_BASE     0x0c900000UL
#define UP_CTL      (0x0f100000UL + 0x1000 * 101)

#ifndef BM_BOARD_MODEL
static int check_windows(void)
{
	ofnode arb = ofnode_path("/soc@0/arbiter@c400000");
	ofnode tlmm = ofnode_path("/soc@0/pinctrl@f100000");
	fdt_size_t size;
	int i;

	/* DEV19 already checked core, map, observer, BUS0 owner, USID and
	 * board identity. Also bind the two additional windows before use.
	 */
	if (current_el() != 1 || !ofnode_valid(arb) || !ofnode_valid(tlmm))
		return -ENODEV;
	i = ofnode_stringlist_search(arb, "reg-names", "chnls");
	if (i < 0 || ofnode_get_addr_size_index(arb, i, &size) != RW_BASE ||
	    size != 0x400000 ||
	    ofnode_get_addr_size_index(tlmm, 0, &size) != 0x0f100000 ||
	    size < 0x1000 * 101 + 8)
		return -ERANGE;
	return 0;
}

static unsigned long ticks(void)
{
	unsigned long value;

	asm volatile("isb\n\tmrs %0, cntvct_el0" : "=r"(value) : : "memory");
	return value;
}

static unsigned long frequency(void)
{
	unsigned long value;

	asm volatile("mrs %0, cntfrq_el0" : "=r"(value));
	return value;
}

static int psci_once(int off)
{
	struct pt_regs regs = { 0 };

	if (current_el() != 1)
		return -EPERM;
	regs.regs[0] = off ? ARM_PSCI_0_2_FN_SYSTEM_OFF : ARM_PSCI_0_2_FN_SYSTEM_RESET;
	asm volatile("dsb sy" : : : "memory");
	smc_call(&regs); /* /soc/psci method=smc, checked by ylp_board_read */
	return -EIO;
}
#endif

enum page { REV, PON, WDT, SDAM, PAGES };
static const unsigned int ppid[PAGES] = { 1, 0x13, 0x15, 0x71 };

static struct {
	unsigned int apid[PAGES];
	unsigned int last, stable, blocked, released, confirm;
	unsigned long last_pet, hz;
	int ready, final, failed;
} keys;

static int init_channels(void)
{
	unsigned int count, i, p, id;
	int rc;

	if (keys.ready)
		return 0;
	rc = check_windows();
	if (rc)
		return rc;
	if (readl((void *)ARB_BASE) >> 28 != 8)
		return -ENODEV;
	count = readl((void *)(ARB_BASE + 4)) & 0x1fff;
	if (!count || count == 0x1fff)
		return -ENODEV;
	for (p = 0; p < PAGES; p++)
		keys.apid[p] = ~0U;
	for (i = 0; i < count; i++) {
		id = readl((void *)(MAP_BASE + 4 * i)) & 0x1fff;
		for (p = 0; p < PAGES; p++)
			if (ppid[p] == id && (keys.apid[p] == ~0U ||
			    !(readl((void *)(OWNER_BASE + 4 * i)) & 7)))
				keys.apid[p] = i;
	}
	keys.ready = 1;
	return 0;
}

/* BUS0 v8/v8.5. The observer and owner windows have different strides.
 * Only one byte per transfer. No implicit retry on failure, even for PET.
 */
static int access_byte(enum page page, unsigned int off, unsigned int *val, int write)
{
	unsigned int id = keys.apid[page], n, status;
	void *base;

	if (!keys.ready || id == ~0U ||
	    (readl((void *)(MAP_BASE + 4 * id)) & 0x1fff) != ppid[page])
		return -ENODEV;
	if (write) {
		if ((readl((void *)(OWNER_BASE + 4 * id)) & 7) ||
		    !((page == WDT && off == 0x47 && *val == 0x80) ||
		      (page == SDAM && off == 0x48 && (*val & ~1U) == 4)))
			return -EPERM;
		base = (void *)(RW_BASE + 0x200 * id);
		writel(*val, base + 0x10);
		writel(off << 4, base);
	} else {
		base = (void *)(OBS_BASE + 0x20 * id);
		writel(0x08000000 | (off << 4), base);
	}
	for (n = 0; n < 1000; n++) {
		status = readl(base + 8);
		if (status & 1) {
			if (status != 1)
				return -EIO;
			if (!write)
				*val = readl(base + 0x18) & 0xff;
			return 0;
		}
		udelay(1);
	}
	return -ETIMEDOUT;
}

static int pet(void)
{
	unsigned int val = 0x80;
	int rc = access_byte(WDT, 0x47, &val, 1);

	if (!rc)
		keys.last_pet = ticks();
	return rc;
}

int bm_interactive(void)
{
	unsigned int type, sub, major, minor, enabled;
	int rc;

	if (keys.failed || keys.final)
		return -EPERM;
	if (keys.hz)
		return 0;
	rc = init_channels();
	if (!rc)
		rc = access_byte(REV, 4, &type, 0);
	if (!rc)
		rc = access_byte(REV, 5, &sub, 0);
	if (!rc)
		rc = access_byte(REV, 3, &major, 0);
	if (!rc)
		rc = access_byte(REV, 2, &minor, 0);
	if (!rc && (type != 0x51 || sub != 0x5c || major != 2 || minor))
		rc = -ENODEV;
	if (!rc)
		rc = access_byte(WDT, 0x46, &enabled, 0);
	if (!rc) {
		keys.hz = frequency();
		if (!(enabled & 0x80) || !keys.hz)
			rc = -ENODEV;
	}
	if (!rc)
		rc = pet();
	keys.failed = rc;
	return rc;
}

static int sample_key(void)
{
	unsigned int ctl, state;
	int rc;

	mdelay(5);
	if (keys.hz && ticks() - keys.last_pet >= keys.hz) {
		rc = pet();
		if (rc)
			return rc;
	}
	rc = access_byte(PON, 0x10, &state, 0);
	if (rc)
		return rc;
	/* GEN3 KPDPWR and RESIN status 7:6, plus active-low GPIO101.
	 * Only use an inherited, pulled-up GPIO input owned by TLMM.
	 * No changes to mux, bias, IRQ masks, long-press reset or routing.
	 */
	state >>= 6;
	ctl = readl((void *)UP_CTL);
	if ((ctl & 0x23f) == 3 && (ctl & 0x1800) != 0x800 &&
	    !(readl((void *)(UP_CTL + 4)) & 1))
		state |= 4;
	return state;
}

int bm_poll(void)
{
	int state;

	if (keys.failed || keys.final)
		return -EPERM;
	state = init_channels();
	if (!state)
		state = sample_key();
	if (state < 0) {
		keys.failed = state;
		return state;
	}
	/* Immediately cancel an ambiguous chord. Re-arm on stable all-up.
	 * Never turn a stale power key or a held volume key into a confirm.
	 */
	if ((state & (state - 1)) || (keys.confirm && (state & 5))) {
		keys.blocked = 1;
		keys.confirm = 0;
	}
	if ((unsigned int)state != keys.last) {
		keys.last = state;
		keys.stable = 0;
		return BM_NONE;
	}
	if (keys.stable < 4 && ++keys.stable < 4)
		return BM_NONE;
	if (!state) {
		int event = keys.confirm ? BM_OK : BM_NONE;

		keys.confirm = keys.blocked = 0;
		keys.released = 1;
		return event;
	}
	if (keys.blocked)
		return BM_NONE;
	keys.blocked = 1;
	if (state == 2) {
		keys.confirm = keys.released;
		return BM_NONE;
	}
	return state == 1 ? BM_DOWN : BM_UP;
}

/* Use the exact Linux-side SDAM survey/commit policy, including bit 0,
 * two pre-write comparisons and the final full-byte read-back.
 */
static int read_byte(unsigned int address, unsigned int *value)
{
	return access_byte(SDAM, address & 0xff, value, 0);
}

static int write_reason(unsigned int value)
{
	return access_byte(SDAM, 0x48, &value, 1);
}

#include "reason.h"

int bm_power(enum bm_action action)
{
	struct capture s = { 0 };
	int rc;

	if (keys.failed || keys.final || !keys.hz)
		return -EPERM;
	keys.final = 1;
	if (action == BM_FASTBOOT) {
		rc = survey(&s);
		if (!rc)
			rc = commit_reason(&s);
		if (rc)
			return rc;
	} else if (action != BM_REBOOT && action != BM_OFF) {
		return -EINVAL;
	}
	return psci_once(action == BM_OFF);
}
