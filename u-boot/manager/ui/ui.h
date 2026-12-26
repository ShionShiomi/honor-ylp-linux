/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef YLP_UI_H
#define YLP_UI_H

/* YLP-W00 VB, aligned XRGB8888, pitch 12800. Caller owns the buffer and
 * issues the final store barrier. Strings are NUL-terminated ASCII.
 */
struct ylp_ui_kernel {
	const char *release;    /* NULL or "" = unknown / legacy */
	const char *commit;     /* first 12 characters shown */
	const char *built;      /* ISO 8601 UTC */
	const char *error;      /* optional, replaces details on failure */
};

struct ylp_ui_menu {
	struct ylp_ui_kernel kernel[2];
	unsigned int selected;  /* 0..7, Linux A/B, default, fastboot, rescue, shell, reboot, off */
	unsigned int preferred; /* 0..1 */
	const char *status;     /* optional */
	const char *hint;       /* key bindings, NULL for standard volume/power */
};

void ylp_ui_logo(volatile unsigned int *fb, const char *hint);
void ylp_ui_hint(volatile unsigned int *fb, const char *hint);
void ylp_ui_draw(volatile unsigned int *fb, const struct ylp_ui_menu *menu);

/* Call after draw(), for changes to selected and status only. */
void ylp_ui_update(volatile unsigned int *fb, const struct ylp_ui_menu *menu);

#endif
