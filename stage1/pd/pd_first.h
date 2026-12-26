/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Offline ABI adapter for the first sensors-PD reverse call. No device
 * access, file dispatch or replies. The injected backend is synchronous.
 * The user's space wrapper handle is not copied into the kernel UAPI.
 */
#ifndef YLP_PD_FIRST_H
#define YLP_PD_FIRST_H
#include <errno.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/ioctl.h>
#include "fastrpc.h"

typedef int (*pd_backend)(void *, unsigned long, struct fastrpc_invoke *);
struct pd_call {
	uint32_t context, handle, scalars, size;
};

static inline struct fastrpc_invoke_args pd_buf(void *buf, size_t size)
{
	return (struct fastrpc_invoke_args){
		.ptr = (uintptr_t)buf, .length = size, .fd = -1,
	};
}

static inline int pd_invoke(pd_backend send, void *ctx, uint32_t scalar,
			    struct fastrpc_invoke_args *args)
{
	struct fastrpc_invoke msg = {
		.handle = 7, .sc = scalar, .args = (uintptr_t)args,
	};

	return send(ctx, FASTRPC_IOCTL_INVOKE, &msg);
}

static inline int pd_first(pd_backend send, void *ctx, struct pd_call *call,
			   void *payload, uint32_t capacity)
{
	uint32_t previous[] = { 0, UINT32_MAX, 0, 0 };
	struct fastrpc_invoke_args next[] = {
		pd_buf(previous, sizeof(previous)), pd_buf(NULL, 0),
		pd_buf(call, sizeof(*call)), pd_buf(NULL, 0),
	};
	uint32_t size = 0, fetch[] = { 0, 0, capacity };
	struct fastrpc_invoke_args read[] = {
		pd_buf(fetch, sizeof(fetch)), pd_buf(&size, sizeof(size)),
		pd_buf(payload, capacity),
	};
	int ret;

	ret = send(ctx, FASTRPC_IOCTL_INIT_ATTACH_SNS, NULL);
	if (ret)
		return ret;
	ret = pd_invoke(send, ctx, 0x05000000, NULL);
	if (ret)
		return ret;
	ret = pd_invoke(send, ctx, 0x06020200, next);
	if (ret || !call->size)
		return ret;
	if (call->size > capacity)
		return -EMSGSIZE;
	fetch[0] = call->context;
	ret = pd_invoke(send, ctx, 0x07010200, read);
	if (ret)
		return ret;
	return size == call->size ? 0 : -EBADMSG;
}
#endif
