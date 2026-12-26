// SPDX-License-Identifier: GPL-2.0-only
/* One memory-only namespace per service lifetime. Reuse the pinned argument
 * codec, operations, handles and listener2 without exporting its private ABI. */
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>
#include "service.h"
#include "registry.c"

#define BASE "/mnt/vendor/persist/sensors/registry"
#define CFG "/vendor/etc/sensors/"
#define PRODUCT "/proc/device-tree/honor_sensor_info/product_name"
#define VERSION BASE "/sns_reg_version"
#define GROUP_TMP ROOT "/fstempfile"
#define LIMIT 512
static struct blob pool[LIMIT];
static unsigned char *owned[LIMIT];
static struct session service = { .files = pool, .sequence = 64, .scratch = 1 };
static uint32_t prop, prop_refs;
static unsigned versions, configs, lists, ctrl_calls, prop_calls, other_errors;
static unsigned ncall, miss, unsupported, marker, subtype, groups, indexes, writes;
static struct {
	char target[NAME_CAP];
	uint32_t handle, length;
	int opened;
	unsigned char data[MAX_DATA];
} change;

static bool prefix(const char *s, const char *p)
{
	return !strncmp(s, p, strlen(p));
}

static int exact(FILE *f, void *p, size_t n)
{
	return fread(p, 1, n, f) == n;
}

static int load_entries(FILE *f)
{
	char magic[8];
	uint32_t count;
	if (!exact(f, magic, 8) || memcmp(magic, "YLPSPD3\0", 8) ||
	    !exact(f, &count, 4) || !count || count > LIMIT)
		return -EINVAL;
	for (uint32_t j = 0; j < count; j++) {
		uint32_t item[3];
		if (!exact(f, item, sizeof(item)) || !item[0] || item[0] >= NAME_CAP ||
		    !item[1] || item[1] > MAX_DATA)
			return -EINVAL;
		char *name = calloc(item[0] + 1, 1);
		unsigned char *bytes = malloc(item[1]);
		if (!name || !bytes)
			return -ENOMEM;
		if (!exact(f, name, item[0]) || !exact(f, bytes, item[1]) ||
		    strlen(name) != item[0] || lookup(&service, name) || strstr(name, "..") ||
		    !(prefix(name, CFG) || prefix(name, BASE "/") || !strcmp(name, PRODUCT)))
			return -EINVAL;
		pool[j] = (struct blob){name, bytes, item[1], item[2]};
		owned[j] = bytes;
		service.count++;
	}
	const struct blob *product = lookup(&service, PRODUCT);
	if (fgetc(f) != EOF || ferror(f) || !product || product->length != 4 ||
	    memcmp(product->data, "YLP\0", 4) || !lookup(&service, CFG "sns_reg_config") ||
	    !lookup(&service, CFG "config/json.lst") || !lookup(&service, INDEX))
		return -EINVAL;
	const struct blob *config = lookup(&service, CFG "sns_reg_config");
	const struct blob *version = lookup(&service, VERSION);
	const unsigned char *lf = memchr(config->data, '\n', config->length);
	int match = version && lf && version->length == (size_t)(lf - config->data) &&
		    !memcmp(config->data, version->data, version->length);
	fprintf(stderr, "snapshot entries=%u subtype=YLP version_line_match=%d\n", count, match);
	return 0;
}

int snapshot_load(const char *file)
{
	struct stat st;
	int fd = open(file, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
	if (fd < 0)
		return -errno;
	if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size > (8 << 20)) {
		close(fd);
		return -EINVAL;
	}
	FILE *f = fdopen(fd, "rb");
	if (!f) {
		close(fd);
		return -errno;
	}
	int rc = load_entries(f);
	fclose(f);
	return rc;
}

static int control_call(struct args *a)
{
	unsigned char *r = a->o[0].p;
	if (a->method == 0 && shape(a, 2, 2, 8, 8)) {
		const char *name = str_arg(a, 1, 0);
		if (name && !strcmp(name, "sns_registry")) {
			if (u32(a->i[0].p+4) > a->o[1].n)
				return BAD;
			if (!prop_refs++)
				prop = ++service.sequence;
			set32(r, prop);
			return 0;
		}
	}
	if (a->method == 1 && shape(a, 1, 2, 8, 4) && prop_refs &&
	    u32(a->i[0].p) == prop && u32(a->i[0].p+4) <= a->o[1].n) {
		prop_refs--;
		return 0;
	}
	return remote(&service, a);
}

static int property(struct args *a)
{
	if (a->method || !shape(a, 2, 1, 8, 92) || !str_arg(a, 1, 0))
		return BAD;
	uint32_t n = u32(a->i[0].p + 4);
	/* No Android properties on Linux. Preserve the skeleton's empty default.
	 * unpack already zeroes output. Do not substitute any hardware facts. */
	return n >= 92 && n <= a->o[0].n ? 0 : BAD;
}

static int replace_ram(const char *dst)
{
	if (!change.length)
		return EINVAL;
	for (unsigned j = 0; j < service.count; j++) {
		struct blob *b = &pool[j];
		if (strcmp(b->name, dst))
			continue;
		unsigned char *data = malloc(change.length);
		if (!data)
			return ENOMEM;
		memcpy(data, change.data, change.length);
		free(owned[j]);
		owned[j] = data;
		b->data = data;
		b->length = change.length;
		change.length = 0;
		writes++;
		return 0;
	}
	return ENOENT;
}

#ifdef YLP_CAMERA_OBSERVE
/* Called by the single listener only after files() returned ENOENT.
 * Record a failed lookup, never the filename or a claim about ownership. */
static void camera_miss(struct args *a)
{
	static const char dir[] = "/vendor/lib64/camera/";
	static bool seen[32];
	const char *path;

	switch (a->method) {
	case 0:
	case 19:
		/* file_open() has already validated the environment and r/rb. */
		path = a->method == 19 ? str_arg(a, 3, 8) : str_arg(a, 1, 0);
		break;
	case 31:
		if (!shape(a, 2, 1, 8, 96) || u32(a->i[0].p) != 31)
			return;
		path = str_arg(a, 1, 4);
		break;
	default:
		return;
	}
	if (seen[a->method] || !path || !prefix(path, dir))
		return;
	const char *leaf = path + sizeof(dir) - 1;
	size_t len = strlen(leaf);
	if (len <= 3 || strchr(leaf, '/') || strcmp(leaf + len - 3, ".pb"))
		return;
	seen[a->method] = true;
	fprintf(stderr, "ylp-camera-pd miss method=%u\n", a->method);
}
#endif

/* Firmware safe-write uses one temporary sibling followed by close/rename.
 * Support existing registry groups and direct version/index fallback, never
 * allow a request to create a host file or replace vendor and FDT inputs. */
static int standard(struct args *a)
{
	if ((a->method == 19 || a->method == 0) &&
	    (a->method == 19 ? shape(a, 5, 1, 16, 4) : shape(a, 3, 1, 8, 4))) {
		int n = a->method == 19 ? 2 : 0;
		const char *path = str_arg(a, n+1, 4*n);
		const char *mode = str_arg(a, n+2, 4*n+4);
		if (!path || !mode)
			return BAD;
		if (n) {
			const char *env = str_arg(a, 1, 0), *sep = str_arg(a, 2, 4);
			if (!env || !sep || strcmp(env, PATH_ENV) || strcmp(sep, ";"))
				return UNSUPPORTED;
		}
		if (!strcmp(mode, "w") || !strcmp(mode, "wb")) {
			if (!strcmp(path, MARKER) || !strcmp(path, TMPFILE))
				return files(&service, a);
			if (change.opened)
				return EBUSY;
			if (service.marker.length != 3 || strlen(path) >= NAME_CAP ||
			    (strcmp(path, GROUP_TMP) &&
			     (!(prefix(path, ROOT "/") || !strcmp(path, VERSION) ||
			        !strcmp(path, INDEX)) || !lookup(&service, path))))
				return EROFS;
			strcpy(change.target, path);
			change.handle = ++service.sequence;
			change.length = 0;
			change.opened = 1;
			set32(a->o[0].p, change.handle);
			return 0;
		}
	}
	if (change.opened && a->ni && a->i[0].n >= 4 &&
	    u32(a->i[0].p) == change.handle) {
		if (a->method == 5 && shape(a, 2, 1, 8, 8)) {
			uint32_t n = u32(a->i[0].p+4);
			if (n > a->i[1].n || n > MAX_DATA - change.length)
				return EFBIG;
			memcpy(change.data + change.length, a->i[1].p, n);
			change.length += n;
			set32(a->o[0].p, n);
			return 0;
		}
		if (a->method == 3 && shape(a, 1, 0, 4, 0)) {
			change.opened = 0;
			if (!strcmp(change.target, GROUP_TMP))
				return 0;
			int rc = replace_ram(change.target);
			if (!rc && !strcmp(change.target, INDEX))
				service.saved_index = (struct blob){};
			return rc;
		}
		return UNSUPPORTED;
	}
	if (a->method == 31 && shape(a, 3, 0, 12, 0) && u32(a->i[0].p) == 33) {
		const char *src = str_arg(a, 1, 4), *dst = str_arg(a, 2, 8);
		if (!src || !dst)
			return BAD;
		if (!strcmp(src, GROUP_TMP) && !strcmp(change.target, src) &&
		    !change.opened && prefix(dst, ROOT "/") && strcmp(dst, MARKER))
			return replace_ram(dst);
		if (!strcmp(src, TMPFILE) && !strcmp(dst, VERSION) &&
		    service.temporary.length && !change.opened && !change.length) {
			memcpy(change.data, service.temp_data, service.temporary.length);
			change.length = service.temporary.length;
			int rc = replace_ram(dst);
			if (!rc)
				service.temporary = (struct blob){};
			return rc;
		}
	}
	if (a->method == 4 && shape(a, 1, 2, 8, 8)) {
		for (unsigned j = 0; j < 16; j++) {
			const struct cursor *f = &service.fd[j];
			if (f->file && f->handle == u32(a->i[0].p)) {
				int rc = files(&service, a);
				if (!rc && u32(a->o[0].p)) {
					const char *name = f->file->name;
					subtype += !strcmp(name, PRODUCT);
					groups += prefix(name, ROOT "/") && strcmp(name, MARKER);
					indexes += !strcmp(name, INDEX);
					versions += !strcmp(name, VERSION);
					lists += !strcmp(name, CFG "config/json.lst");
					configs += prefix(name, CFG "config/") &&
						   strcmp(name, CFG "config/json.lst");
				}
				return rc;
			}
		}
	}
#ifdef YLP_CAMERA_OBSERVE
	int rc = files(&service, a);
	if (rc == ENOENT)
		camera_miss(a);
	return rc;
#else
	return files(&service, a);
#endif
}

void counts(void)
{
	fprintf(stderr, "files calls=%u subtype_reads=%u dir=%u index_reads=%u group_reads=%u ram_changes=%u missing=%u unsupported=%u\n",
		ncall, subtype, marker, indexes, groups, writes, miss, unsupported);
	fprintf(stderr, "progress control=%u properties=%u version_reads=%u list_reads=%u config_reads=%u errors_other=%u std_refs=%u prop_refs=%u\n",
		ctrl_calls, prop_calls, versions, lists, configs, other_errors,
		service.module_refs, prop_refs);
}

int answer(struct exchange *x)
{
	struct args a = {};
	uint32_t h = x->current.handle;
	int rc = unpack(x, &a);
	const char *kind = "decode";
	if (!rc) {
		if (!h) {
			kind = "control";
			ctrl_calls++;
			rc = control_call(&a);
		} else if (service.module_refs && h == service.service) {
			kind = "files";
			rc = standard(&a);
		} else if (prop_refs && h == prop) {
			kind = "property";
			prop_calls++;
			rc = property(&a);
		} else {
			kind = "unknown";
			rc = UNSUPPORTED;
		}
	}
	if (rc)
		x->reply_size = 0;
	ncall++;
	bool important = (!marker && service.marker.length == 3);
	if (rc == ENOENT)
		important |= !miss++;
	else if (rc == UNSUPPORTED)
		important |= !unsupported++;
	else if (rc)
		important |= !other_errors++;
	marker = service.marker.length == 3;
	if (important || ncall == 1 || !(ncall % 128)) {
		fprintf(stderr, "dispatch class=%s method=%u rc=%d\n", kind, a.method, rc);
		counts();
	}
	return rc;
}
