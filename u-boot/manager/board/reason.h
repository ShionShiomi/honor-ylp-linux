/* SPDX-License-Identifier: GPL-2.0-only */
/* Counters bound the requests including the last checked read. */
#define SDAM_BYTES 0x7144
#define REASON 0x7148
#define MODE_MASK 0xfeu
#define BOOT_BIT 0x04u

enum step { COLD, STOPPED, READY, VERIFIED };
struct capture {
	enum step step;
	unsigned int size, before, reads, writes;
	int rc;
};

static int survey(struct capture *s)
{
	unsigned int second;
	int rc;

	if (s->step != COLD)
		return -EALREADY;
	s->step = STOPPED;
	s->reads++;
	rc = read_byte(SDAM_BYTES, &s->size);
	if (!rc && (!s->size || s->size > 6))
		rc = -ERANGE;
	if (!rc) {
		s->reads++;
		rc = read_byte(REASON, &s->before);
	}
	if (!rc && (s->before & MODE_MASK))
		rc = -EBUSY;
	if (!rc) {
		s->reads++;
		rc = read_byte(REASON, &second);
		if (!rc && second != s->before)
			rc = -ESTALE;
	}
	if (!rc)
		s->step = READY;
	return s->rc = rc;
}

static int commit_reason(struct capture *s)
{
	unsigned int raw, i;
	int rc;

	if (s->step != READY)
		return -EPERM;
	s->step = STOPPED;
	/* Validate both samples, including the exact input to the write. */
	for (i = 0; i < 2; i++) {
		s->reads++;
		rc = read_byte(REASON, &raw);
		if (rc)
			break;
		if (raw != s->before || (raw & MODE_MASK)) {
			rc = -ESTALE;
			break;
		}
	}
	if (!rc) {
		s->writes++;
		rc = write_reason(raw | BOOT_BIT);
	}
	if (!rc) {
		s->reads++;
		rc = read_byte(REASON, &raw);
		if (!rc && raw != (s->before | BOOT_BIT))
			rc = -EIO;
	}
	if (!rc)
		s->step = VERIFIED;
	return s->rc = rc;
}
