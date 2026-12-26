// SPDX-License-Identifier: GPL-2.0-only
/* Foreground, one client, two threads. No implicit launch, retry or reattach. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>
#include "service.h"

static struct exchange x;
static int fd, events[2], listener_rc;
static pthread_mutex_t ready_lock = PTHREAD_MUTEX_INITIALIZER;
static atomic_int stopping, done;
static volatile sig_atomic_t stop_request;
static unsigned fetches;

static void notify(char c)
{
	int save = errno;
	ssize_t n = write(events[1], &c, 1);
	(void)n;
	errno = save;
}

static void signal_handler(int sig)
{
	if (sig != SIGUSR1) {
		stop_request = 1;
		notify('S');
	}
}

static int transport(void *opaque, unsigned long cmd, struct fastrpc_invoke *msg)
{
	(void)opaque;
	if (msg && msg->handle == 7) {
		if (atomic_load(&stopping))
			return -ECANCELED;
		fetches += msg->sc == 0x07010200;
	}
	int rc = ioctl(fd, cmd, msg);
	return rc < 0 ? -errno : rc;
}

static void *listen_pd(void *arg)
{
	(void)arg;
	int rc = pd_invoke(transport, NULL, 0x05000000, NULL);
	fprintf(stderr, "listener1.init2 rc=%d\n", rc);
	if (!rc) {
		notify('R');
		int reply = -1;
		while (!atomic_load(&stopping)) {
			rc = registry_next(transport, NULL, &x, reply);
			if (rc)
				break;
			reply = answer(&x);
		}
	}
	pthread_mutex_lock(&ready_lock);
	listener_rc = rc;
	atomic_store(&done, 1);
	pthread_mutex_unlock(&ready_lock);
	notify('E');
	return NULL;
}

static char event(int timeout)
{
	struct pollfd p = { .fd = events[0], .events = POLLIN };
	char c;
	int n = poll(&p, 1, timeout);
	if (stop_request)
		return 'S';
	return n == 1 && read(events[0], &c, 1) == 1 ? c : '?';
}

#include "ready.h"
static int serve(int seconds)
{
	struct sigaction act = { .sa_handler = signal_handler };
	sigset_t mask;
	sigemptyset(&act.sa_mask);
	if (pipe2(events, O_CLOEXEC | O_NONBLOCK) || sigaction(SIGUSR1, &act, NULL) ||
	    sigaction(SIGTERM, &act, NULL) || sigaction(SIGINT, &act, NULL) ||
	    sigaction(SIGALRM, &act, NULL))
		return -errno;
	sigemptyset(&mask);
	sigaddset(&mask, SIGALRM);
	sigaddset(&mask, SIGINT);
	sigaddset(&mask, SIGTERM);
	fd = open("/dev/fastrpc-adsp-secure", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
	if (fd < 0)
		return -errno;
	struct stat st;
	int rc = -ENODEV;
	pthread_t tid;
	struct provider p = { .send = transport };
	if (fstat(fd, &st) || !S_ISCHR(st.st_mode))
		goto out;
	alarm(12);
	rc = transport(NULL, FASTRPC_IOCTL_INIT_ATTACH_SNS, NULL);
	fprintf(stderr, "attach_sns rc=%d\n", rc);
	if (!rc && stop_request)
		rc = -ECANCELED;
	if (rc)
		goto out;
	/* Only the control thread handles the session deadline. */
	rc = -pthread_sigmask(SIG_BLOCK, &mask, NULL);
	if (rc)
		goto out;
	rc = -pthread_create(&tid, NULL, listen_pd, NULL);
	pthread_sigmask(SIG_UNBLOCK, &mask, NULL);
	if (rc)
		goto out;
	char e = event(12000);
	if (e == 'R' && !atomic_load(&done) && !stop_request) {
		rc = provider_register(&p);
		fprintf(stderr, "default open=%d registered=%d rc=%d\n", p.opened, p.registered, rc);
		/* Registration can finish after NEXT2 has already returned. */
		if (!rc) {
			pthread_mutex_lock(&ready_lock);
			if (stop_request)
				rc = -ECANCELED;
			else if (atomic_load(&done))
				rc = listener_rc ? listener_rc : -EPIPE;
			else if (!seconds)
				rc = notify_registered();
			pthread_mutex_unlock(&ready_lock);
		}
		if (!rc) {
			alarm(seconds);
			e = event(-1);
			if (e != 'S')
				rc = -EPIPE;
		}
	} else {
		rc = -EIO;
	}
	alarm(10);
	/* Let the listener finish any module-close callbacks. No new subscriptions. */
	if (p.opened) {
		int err = provider_close(&p);
		fprintf(stderr, "default.close rc=%d\n", err);
		if (!rc)
			rc = err;
	}
	atomic_store(&stopping, 1);
	if (!atomic_load(&done))
		pthread_kill(tid, SIGUSR1);
	struct pollfd exit_event = { .fd = events[0], .events = POLLIN };
	for (unsigned j = 0; j < 20 && !atomic_load(&done); j++) {
		char buf[32];
		if (poll(&exit_event, 1, 100) > 0) {
			ssize_t n = read(events[0], buf, sizeof(buf));
			(void)n;
		}
	}
	if (!atomic_load(&done)) {
		fprintf(stderr, "listener exit unconfirmed\n");
		_exit(3);
	}
	pthread_join(tid, NULL);
	counts();
	fprintf(stderr, "listener exit rc=%d fetches=%u\n", listener_rc, fetches);
	if (listener_rc && listener_rc != -ECANCELED && listener_rc != -EINTR && !rc)
		rc = listener_rc;
out:
	alarm(0);
	int err = close(fd);
	if (!rc && err)
		rc = -errno;
	fprintf(stderr, "fd.close=%d group_release=unobserved\n", err);
	return rc;
}

int main(int argc, char **argv)
{
	int system_service = argc == 3 && !strcmp(argv[1], "--system");
	int run = argc == 4 && !strcmp(argv[1], "--serve");
	if (!system_service && !run && !(argc == 3 && !strcmp(argv[1], "--check"))) {
		fprintf(stderr, "usage: ylp-sensors-pd --system SNAPSHOT | --check SNAPSHOT | --serve SNAPSHOT SECONDS\n");
		return 2;
	}
	long seconds = 0;
	if (run) {
		char *tail;
		seconds = strtol(argv[3], &tail, 10);
		if (*tail || seconds < 1 || seconds > 3600)
			return 2;
	}
	int rc = snapshot_load(argv[2]);
	if (!rc && (run || system_service))
		rc = serve(seconds);
	fprintf(stderr, "session rc=%d\n", rc);
	return rc ? 1 : 0;
}
