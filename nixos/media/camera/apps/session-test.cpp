// SPDX-License-Identifier: LGPL-2.1-or-later
// Run only via dbus-run-session, never on a desktop bus.
#include <atomic>
#include <cassert>
#include <cstdio>
#include <future>
#include <thread>

#include <libcamera/base/event_dispatcher.h>
#include <libcamera/base/thread.h>

#include "ylp_session.h"

using namespace libcamera;

static constexpr char name[] = "org.gnome.ScreenSaver";
static constexpr char path[] = "/org/gnome/ScreenSaver";

static std::atomic_bool lockDuringQuery;

static int getActive(sd_bus_message *message, void *data, sd_bus_error *)
{
	auto *active = static_cast<int *>(data);
	int snapshot = *active;
	if (lockDuringQuery.exchange(false)) {
		/* A later lock supersedes the snapshot before the client gets its reply. */
		*active = 1;
		assert(sd_bus_emit_signal(sd_bus_message_get_bus(message), path, name,
					  "ActiveChanged", "b", *active) >= 0);
	}
	return sd_bus_reply_method_return(message, "b", snapshot);
}

static int announce(sd_bus_message *message, void *data, sd_bus_error *)
{
	int advertised;
	auto *active = static_cast<int *>(data);
	assert(sd_bus_message_read(message, "bb", active, &advertised) > 0);
	assert(sd_bus_emit_signal(sd_bus_message_get_bus(message), path, name,
				  "ActiveChanged", "b", advertised) >= 0);
	return sd_bus_reply_method_return(message, "");
}

static bool finished;

static int finish(sd_bus_message *msg, void *, sd_bus_error *)
{
	finished = true;
	return sd_bus_reply_method_return(msg, "");
}

static void fixture(std::promise<void> started)
{
	static const sd_bus_vtable methods[] = {
		SD_BUS_VTABLE_START(0),
		SD_BUS_METHOD("GetActive", "", "b", getActive, SD_BUS_VTABLE_UNPRIVILEGED),
		SD_BUS_METHOD("Announce", "bb", "", announce, SD_BUS_VTABLE_UNPRIVILEGED),
		SD_BUS_METHOD("Finish", "", "", finish, SD_BUS_VTABLE_UNPRIVILEGED),
		SD_BUS_VTABLE_END
	};
	int active = 0;
	sd_bus *bus = nullptr;
	assert(sd_bus_open_user(&bus) >= 0);
	assert(sd_bus_add_object_vtable(bus, nullptr, path, name, methods, &active) >= 0);
	assert(sd_bus_request_name(bus, name, 0) >= 0);
	started.set_value();
	while (!finished) {
		int ret = sd_bus_process(bus, nullptr);
		assert(ret >= 0);
		if (!ret)
			assert(sd_bus_wait(bus, 1000000) >= 0);
	}
	sd_bus_flush_close_unref(bus);
}

int main()
{
	assert(getenv("YLP_PRIVATE_BUS"));
	std::promise<void> started;
	auto ready = started.get_future();
	std::thread server(fixture, std::move(started));
	ready.wait();
	sd_bus *client = nullptr;
	assert(sd_bus_open_user(&client) >= 0);
	YlpSession guard;
	int actual = -1;
	guard.locked.connect(&guard, [&](bool next) { actual = next; });
	assert(guard.open() == 0);
	assert(guard.unlocked());
	auto change = [&](bool state, bool advertised) {
		actual = -1;
		assert(sd_bus_call_method(client, name, path, name, "Announce", nullptr,
					  nullptr, "bb", state, advertised) >= 0);
		while (actual == -1)
			Thread::current()->eventDispatcher()->processEvents();
		assert(actual == state);
	};
	change(true, true);
	YlpSession second;
	assert(second.open() == -EACCES);
	second.close();
	change(true, false); // Stale unlock hint, GetActive still reports locked.
	lockDuringQuery = true;
	actual = -1;
	assert(sd_bus_call_method(client, name, path, name, "Announce", nullptr,
				  nullptr, "bb", 0, 0) >= 0);
	while (actual == -1)
		Thread::current()->eventDispatcher()->processEvents();
	assert(actual == 1 && !lockDuringQuery);
	change(false, false);
	guard.close();
	assert(!guard.unlocked());
	assert(guard.open() == 0);
	actual = -1;
	assert(sd_bus_call_method(client, name, path, name, "Finish", nullptr,
				  nullptr, "") >= 0);
	server.join();
	while (actual == -1)
		Thread::current()->eventDispatcher()->processEvents();
	assert(actual == 1 && !guard.unlocked());
	guard.close();
	sd_bus_close_unref(client);
	puts("PASS session open/lock, locked open denied, stale hint, lock during query, unlock, close, reopen and lost owner");
}
