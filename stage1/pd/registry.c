// SPDX-License-Identifier: GPL-2.0-only
/* Little-endian ARM64 FastRPC listener2 read model. No real ioctl backend. */
#include <stdbool.h>
#include <string.h>
#include "registry.h"

#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "Requires little-endian fixed-width scalar buffers"
#endif

#define BAD 14
#define UNSUPPORTED 20
#define PATH_ENV "ADSP_LIBRARY_PATH"
struct part {
	unsigned char *p;
	uint32_t n;
};
struct args {
	struct part i[5], o[2];
	unsigned ni, no, method;
};

static uint32_t u32(const void *p)
{
	uint32_t v;
	memcpy(&v, p, sizeof(v));
	return v;
}

static uint64_t u64(const void *p)
{
	uint64_t v;
	memcpy(&v, p, sizeof(v));
	return v;
}

static void set32(void *p, uint32_t v)
{
	memcpy(p, &v, sizeof(v));
}

static void set64(void *p, uint64_t v)
{
	memcpy(p, &v, sizeof(v));
}

static bool take(uint32_t *offset, uint32_t n, uint32_t end, uint32_t *start)
{
	uint32_t pos = *offset;
	if (n)
		pos = (pos + 7) & ~7u;
	if (pos > end || n > end - pos)
		return false;
	*start = pos;
	*offset = pos + n;
	return true;
}

/* libadsprpc 54594..54680 inputs, 547f4..548b8 sizes, 54d34..54e78 output. */
static int unpack(struct exchange *x, struct args *a)
{
	uint32_t sc = x->current.scalars, size = x->current.size, pos = 0;
	uint32_t reply = 0, start, n;

	x->reply_size = 0;
	a->method = (sc >> 24) & 31;
	a->ni = (sc >> 16) & 255;
	a->no = (sc >> 8) & 255;
	if ((sc & 255) || size > MAX_DATA || a->ni > 5 || a->no > 2)
		return BAD;
	for (unsigned j = 0; j < a->ni; j++) {
		if (size - pos < 4)
			return BAD;
		n = u32(x->in + pos);
		pos += 4;
		if (!take(&pos, n, size, &start))
			return BAD;
		a->i[j] = (struct part){x->in + start, n};
	}
	if (size - pos != a->no * 4)
		return BAD;
	for (unsigned j = 0; j < a->no; j++) {
		n = u32(x->in + pos);
		pos += 4;
		if (MAX_DATA - reply < 4)
			return BAD;
		set32(x->out + reply, n);
		reply += 4;
		uint32_t pad = reply;
		if (!take(&reply, n, MAX_DATA, &start))
			return BAD;
		memset(x->out + pad, 0, reply - pad);
		a->o[j] = (struct part){x->out + start, n};
	}
	x->reply_size = reply;
	return 0;
}

static const char *str_arg(struct args *a, unsigned idx, unsigned offset)
{
	if (idx >= a->ni || a->i[0].n < offset + 4)
		return NULL;
	uint32_t n = u32(a->i[0].p + offset);
	struct part s = a->i[idx];
	if (!n || n > s.n || s.p[n - 1] || memchr(s.p, 0, n - 1))
		return NULL;
	return (const char *)s.p;
}

static bool shape(const struct args *a, unsigned in, unsigned out,
		  uint32_t hdr, uint32_t result)
{
	return a->ni == in && a->no == out && a->i[0].n >= hdr &&
	       (!out || a->o[0].n >= result);
}

static const struct blob *lookup(struct session *s, const char *name)
{
	if (s->saved_index.name && !strcmp(name, INDEX))
		return &s->saved_index;
	if (s->marker.name && !strcmp(name, MARKER))
		return &s->marker;
	for (unsigned j = 0; j < s->count; j++)
		if (!strcmp(name, s->files[j].name))
			return &s->files[j];
	return NULL;
}

static int remote(struct session *s, struct args *a)
{
	unsigned char *r = a->o[0].p;
	if (a->method == 0 && shape(a, 2, 2, 8, 8)) {
		const char *module = str_arg(a, 1, 0);
		if (!module || u32(a->i[0].p + 4) > a->o[1].n)
			return BAD;
		if (strcmp(module, "apps_std"))
			return UNSUPPORTED;
		if (!s->module_refs)
			s->service = ++s->sequence;
		s->module_refs++;
		set32(r, s->service);
		set32(r + 4, 0);
		return 0;
	}
	if (a->method == 1 && shape(a, 1, 2, 8, 4)) {
		if (u32(a->i[0].p + 4) > a->o[1].n ||
		    !s->module_refs || u32(a->i[0].p) != s->service)
			return BAD;
		s->module_refs--;
		return 0;
	}
	return UNSUPPORTED;
}

static int file_open(struct session *s, struct args *a)
{
	/* b234f27c -> b23dcffc uses method 19, including absolute paths. */
	bool env = a->method == 19;
	if (!shape(a, env ? 5 : 3, 1, env ? 16 : 8, 4))
		return BAD;
	if (env) {
		const char *name = str_arg(a, 1, 0), *sep = str_arg(a, 2, 4);
		if (!name || !sep || strcmp(name, PATH_ENV) || strcmp(sep, ";"))
			return UNSUPPORTED;
	}
	const char *path = str_arg(a, env ? 3 : 1, env ? 8 : 0);
	const char *mode = str_arg(a, env ? 4 : 2, env ? 12 : 4);
	if (!path || !mode)
		return BAD;
	const struct blob *b = lookup(s, path);
	bool write_marker = !strcmp(path, MARKER) &&
			    (!strcmp(mode, "w") || !strcmp(mode, "wb"));
	bool write_index = !strcmp(path, TMPFILE) &&
			   (!strcmp(mode, "w") || !strcmp(mode, "wb"));
	if (s->scratch && write_index && s->marker.length == 3) {
		s->temporary = (struct blob){TMPFILE, s->temp_data, 0, 0};
		b = &s->temporary;
	} else if (write_marker && s->scratch) {
		s->marker = (struct blob){MARKER, s->marker_data, 0, 0};
		b = &s->marker;
	} else if (strcmp(mode, "r") && strcmp(mode, "rb")) {
		return EROFS;
	}
	if (!b)
		return ENOENT;
	for (unsigned j = 0; j < 16; j++) {
		if (s->fd[j].file)
			continue;
		s->fd[j] = (struct cursor){b, 0, ++s->sequence,
			write_marker ? MARK : write_index ? INDEX_TMP : READING};
		set32(a->o[0].p, s->fd[j].handle);
		return 0;
	}
	return EMFILE;
}

static int file_io(struct session *s, struct args *a)
{
	unsigned char *in = a->i[0].p, *out = a->o[0].p;
	if (!a->ni || a->i[0].n < 4)
		return BAD;
	struct cursor *f = NULL;
	for (unsigned j = 0; j < 16; j++)
		if (s->fd[j].file && s->fd[j].handle == u32(in))
			f = &s->fd[j];
	if (!f)
		return EBADF;
	uint32_t length = f->file->length, pos = f->pos;
	if (pos > length)
		return EINVAL;
	switch (a->method) {
	case 3:
		if (!shape(a, 1, 0, 4, 0))
			return BAD;
		*f = (struct cursor){};
		return 0;
	case 4: {
		if (!shape(a, 1, 2, 8, 8) || u32(in + 4) > a->o[1].n || f->access != READING)
			return BAD;
		uint32_t want = u32(in + 4);
		uint32_t got = want < length - pos ? want : length - pos;
		memcpy(a->o[1].p, f->file->data + pos, got);
		f->pos += got;
		set32(out, got);
		set32(out + 4, got < want); /* fread then feof, followed by clearerr */
		return 0;
	}
	case 5: {
		if (!shape(a, 2, 1, 8, 8) || u32(in + 4) > a->i[1].n)
			return BAD;
		uint32_t n = u32(in + 4);
		if (f->access == MARK && n == 3 && !pos && !memcmp(a->i[1].p, "DIR", 3)) {
			memcpy(s->marker_data, a->i[1].p, 3);
			s->marker.length = f->pos = 3;
		} else if (f->access == INDEX_TMP && pos == length && n <= MAX_DATA - pos) {
			memcpy(s->temp_data + pos, a->i[1].p, n);
			s->temporary.length = f->pos = pos + n;
		} else {
			return EROFS;
		}
		set32(out, n);
		return 0;
	}
	case 8:
		if (!shape(a, 1, 1, 4, 4))
			return BAD;
		set32(out, pos);
		return 0;
	case 9: {
		if (!shape(a, 1, 0, 12, 0))
			return BAD;
		uint32_t whence = u32(in + 8);
		int64_t at = (int32_t)u32(in + 4);
		at += whence == 2 ? length : whence == 1 ? pos : 0;
		if (whence > 2 || at < 0 || at > length)
			return EINVAL;
		f->pos = at;
		return 0;
	}
	case 10:
		if (!shape(a, 1, 1, 4, 8))
			return BAD;
		set64(out, length);
		return 0;
	default:
		return UNSUPPORTED;
	}
}

static int files(struct session *s, struct args *a)
{
	const char *path;
	switch (a->method) {
	case 0:
	case 19:
		return file_open(s, a);
	case 3: case 4: case 5: case 8: case 9: case 10:
		return file_io(s, a);
	case 26:
		if (!shape(a, 2, 1, 4, 8) || !(path = str_arg(a, 1, 0)))
			return BAD;
		if (strcmp(path, ROOT) && strcmp(path, ROOT "/"))
			return ENOENT;
		if (s->directory)
			return EBUSY;
		s->directory = ++s->sequence;
		s->index = 0;
		set64(a->o[0].p, s->directory);
		return 0;
	case 27:
	case 28: {
		bool close = a->method == 27;
		if (!shape(a, 1, close ? 0 : 1, 8, 264) ||
		    !s->directory || u64(a->i[0].p) != s->directory)
			return BAD;
		if (close) {
			s->directory = 0;
			return 0;
		}
		unsigned char *result = a->o[0].p;
		while (s->index < s->count) {
			const char *name = s->files[s->index++].name;
			if (strncmp(name, ROOT "/", sizeof(ROOT)))
				continue;
			name += sizeof(ROOT);
			if (!name[0] || strchr(name, '/') || strlen(name) >= 255)
				return BAD;
			set32(result, s->index); /* synthetic inode */
			memcpy(result + 4, name, strlen(name) + 1);
			return 0;
		}
		set32(result + 260, 1);
		return 0;
	}
	case 31: {
		/* Extended method 33. Simulate only the parsed-list replacement.
		 * Never perform a filesystem rename or accept a calibration write.
		 */
		if (shape(a, 3, 0, 12, 0) && u32(a->i[0].p) == 33) {
			const char *src = str_arg(a, 1, 4), *dst = str_arg(a, 2, 8);
			if (!src || !dst || !s->scratch || !s->temporary.length ||
			    strcmp(src, TMPFILE) || strcmp(dst, INDEX))
				return EROFS;
			memcpy(s->index_data, s->temp_data, s->temporary.length);
			s->saved_index = (struct blob){INDEX, s->index_data, s->temporary.length, 0};
			s->temporary = (struct blob){};
			return 0;
		}
		if (!shape(a, 2, 1, 8, 96) || u32(a->i[0].p) != 31 ||
		    !(path = str_arg(a, 1, 4)))
			return UNSUPPORTED;
		const struct blob *b = lookup(s, path);
		if (!b)
			return ENOENT;
		/* Original length and optional config mtime. No host metadata. */
		set32(a->o[0].p + 24, 0100444);
		set32(a->o[0].p + 28, 1);
		set64(a->o[0].p + 40, b->length);
		set64(a->o[0].p + 64, b->mtime);
		return 0;
	}
	default:
		return UNSUPPORTED;
	}
}

int registry_dispatch(struct session *s, struct exchange *x)
{
	struct args a = {};
	int rc = unpack(x, &a);

	if (!rc) {
		if (!x->current.handle)
			rc = remote(s, &a);
		else if (s->module_refs && x->current.handle == s->service)
			rc = files(s, &a);
		else
			rc = UNSUPPORTED;
	}
	if (rc)
		x->reply_size = 0;
	return rc;
}

int registry_next(pd_backend fn, void *opaque, struct exchange *x, int result)
{
	uint32_t capacity = x->offered;
	uint32_t prev[] = {x->current.context, result, result ? 0 : x->reply_size, capacity};
	struct fastrpc_invoke_args next[] = {
		pd_buf(prev, sizeof(prev)), pd_buf(x->out, prev[2]),
		pd_buf(&x->current, sizeof(x->current)), pd_buf(x->in, capacity),
	};
	int rc = pd_invoke(fn, opaque, 0x06020200, next);
	if (rc || x->current.size <= capacity)
		return rc;
	if (x->current.size > MAX_DATA)
		return -EMSGSIZE;
	x->offered = (x->current.size + 4095) & ~4095u;
	uint32_t more[] = {x->current.context, capacity, x->offered - capacity}, got = 0;
	struct fastrpc_invoke_args args[] = {
		pd_buf(more, sizeof(more)), pd_buf(&got, sizeof(got)),
		pd_buf(x->in + capacity, more[2]),
	};
	rc = pd_invoke(fn, opaque, 0x07010200, args);
	if (rc)
		return rc;
	/* DSP b23482fc..83fc returns end - (destination - offset).
	 * Require the same full logical size as next2, even at nonzero offset.
	 */
	return got == x->current.size ? 0 : -EBADMSG;
}
