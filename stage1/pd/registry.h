/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef YLP_REGISTRY_H
#define YLP_REGISTRY_H
#include "pd_first.h"

#define MAX_DATA 65536
#define MAX_FILES 256
#define NAME_CAP 256
#define ROOT "/mnt/vendor/persist/sensors/registry/registry"
#define MARKER ROOT "/DIR"
#define TMPFILE "/mnt/vendor/persist/sensors/registry/fstempfile"
#define INDEX "/mnt/vendor/persist/sensors/registry/parsed_file_list.csv"

/* Everything is in memory. Never resolve requests against the host filesystem. */
struct blob {
	const char *name;
	const unsigned char *data;
	uint32_t length;
	uint32_t mtime; /* archived JSON timestamps, otherwise zero in the fixture */
};

struct session {
	const struct blob *files;
	uint32_t count;
	uint32_t service;
	uint32_t module_refs;
	struct cursor {
		const struct blob *file;
		uint32_t pos, handle;
		enum { READING, MARK, INDEX_TMP } access;
	} fd[16];
	uint32_t sequence;
	uint64_t directory;
	uint32_t index;
	int scratch;
	struct blob marker, temporary, saved_index;
	unsigned char temp_data[MAX_DATA], index_data[MAX_DATA];
	unsigned char marker_data[3];
};

struct exchange {
	struct pd_call current;
	uint32_t offered;
	uint32_t reply_size;
	unsigned char in[MAX_DATA], out[MAX_DATA];
};

struct provider {
	pd_backend send;
	void *opaque;
	uint32_t id;
	int opened, registered;
};
int provider_register(struct provider *p);
int provider_close(struct provider *p);

int registry_dispatch(struct session *s, struct exchange *x);
int registry_next(pd_backend fn, void *opaque, struct exchange *x, int result);
#endif
