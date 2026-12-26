// SPDX-License-Identifier: GPL-2.0-only
/* Forward calls on a separate control path. Injected backend only.
 * Never use the local Android wrapper pointer as the remote service ID.
 */
#include "registry.h"

static int control(struct provider *p, uint32_t handle, uint32_t scalar,
		   struct fastrpc_invoke_args *args)
{
	struct fastrpc_invoke msg = {
		.handle = handle, .sc = scalar, .args = (uintptr_t)args,
	};
	return p->send(p->opaque, FASTRPC_IOCTL_INVOKE, &msg);
}

/* remotectl1 method 3 releases the module. This alone does not deinit the
 * process group or prove that the DSP sent a daemon-down notification.
 */
int provider_close(struct provider *p)
{
	if (!p->opened)
		return -EINVAL;
	unsigned char detail[255] = {};
	uint32_t status = UINT32_MAX, request[] = {p->id, sizeof(detail)};
	struct fastrpc_invoke_args v[] = {
		pd_buf(request, sizeof(request)), pd_buf(&status, sizeof(status)),
		pd_buf(detail, sizeof(detail)),
	};
	int rc = control(p, 8, 0x03010200, v);
	if (rc || status)
		return rc ? rc : -EIO;
	p->opened = 0;
	p->registered = 0;
	return 0;
}

/* Listener thread (handle 7) and default listener registration are separate.
 * The URI is the one constructed for adsp by libadsp_default_listener.
 */
int provider_register(struct provider *p)
{
	static char uri[] =
		"file:///libadsp_default_listener1_skel.so?"
		"adsp_default_listener1_skel_handle_invoke&_modver=1.0&_dom=adsp";
	unsigned char detail[255] = {};
	uint32_t request[] = {sizeof(uri), sizeof(detail)};
	uint32_t answer[] = {UINT32_MAX, UINT32_MAX};
	struct fastrpc_invoke_args v[] = {
		pd_buf(request, sizeof(request)), pd_buf(uri, sizeof(uri)),
		pd_buf(answer, sizeof(answer)), pd_buf(detail, sizeof(detail)),
	};
	if (p->opened)
		return -EBUSY;
	int rc = control(p, 8, 0x02020200, v);
	if (rc || answer[1] || answer[0] == UINT32_MAX)
		return rc ? rc : -EIO;
	p->id = answer[0];
	p->opened = 1;
	rc = control(p, p->id, 0x02000000, NULL);
	if (!rc)
		p->registered = 1;
	/* A failed register still leaves an opened module for provider_close. */
	return rc;
}
