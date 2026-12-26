/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef YLP_PD_SERVICE_H
#define YLP_PD_SERVICE_H
#include "registry.h"
int snapshot_load(const char *file);
int answer(struct exchange *x);
void counts(void);
#endif
