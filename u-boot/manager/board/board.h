/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef YLP_MANAGER_BOARD_H
#define YLP_MANAGER_BOARD_H

enum bm_key { BM_NONE, BM_UP, BM_DOWN, BM_OK };
enum bm_action { BM_REBOOT = 1, BM_OFF, BM_FASTBOOT };

/* Call after DEV19 checked board, EE0 and the inherited SPMI observer.
 * Polling takes at least 5 ms. A press gives one volume event. Confirm
 * requires an observed release, press, release. Negative errors are final.
 */
int bm_poll(void);
/* On opening the full menu, including a failed default. Not on countdown. */
int bm_interactive(void);
/* Only after successful UFS stop and owner release. Any return is failure. */
int bm_power(enum bm_action action);

#endif
