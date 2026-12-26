/* SPDX-License-Identifier: GPL-2.0-only */
#include <stddef.h>
#include <sys/socket.h>
#include <sys/un.h>

/* Only signal readiness after the remote registration returned successfully. */
static int notify_registered(void)
{
	const char *name = getenv("NOTIFY_SOCKET");
	struct sockaddr_un addr = { .sun_family = AF_UNIX };
	static const char msg[] = "READY=1";

	if (!name || (*name != '/' && *name != '@') || strlen(name) >= sizeof(addr.sun_path))
		return -EINVAL;
	strcpy(addr.sun_path, name);
	if (*name == '@')
		addr.sun_path[0] = 0;
	int sock = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);
	if (sock < 0)
		return -errno;
	ssize_t n = sendto(sock, msg, sizeof(msg) - 1, MSG_NOSIGNAL | MSG_DONTWAIT,
			   (struct sockaddr *)&addr, offsetof(struct sockaddr_un, sun_path) +
			   strlen(name) + (*name != '@'));
	int result = n < 0 ? -errno : 0;
	close(sock);
	return result;
}
