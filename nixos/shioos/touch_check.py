"""A scoped touch test for a local GNOME or Denial Wayland window on YLP-W00."""
import json
import os
from pathlib import Path
import sys
import time

# The tablet's GNOME installation contains GTK 4 and the Python bindings, but
# keeps them out of the global Python module path. Never fetch or install them.
PYTHON_LIBS = (
    "123p8ylnm1gsnch20zyipfismyrh0jzj-python3.14-pygobject-3.58.1",
    "hzndilpck0wnivsgjgmslay2b2gf1chp-python3.14-pycairo-1.29.0",
)
GI_LIBS = (
    "4rj4apfb63rh78y37lj0igcrllrsrhnk-gtk4-4.24.1",
    "l6q5w0k744gzmfv6dmhpp0ygvf82cwac-glib-2.90.1",
    "1c4g5g6zkxgy2vzqy9d05ikrny1rfyyq-gobject-introspection-1.86.0",
    "4gph1p7ch1kp5cwlfk13fvb97a6bplcs-pango-1.58.2",
    "7vlmjbhxfasbw9c8c51il2p6vx9fyvkh-gdk-pixbuf-2.44.8",
    "k74hjsdh261xnb8jhdx0x8dff16x20qv-graphene-1.10.8",
    "0lm471j1565c24jbixjxdwns6rr09wgd-harfbuzz-14.5.1",
)
TTL = 120
TARGETS = ("top_left", "top_right", "center", "bottom_left", "bottom_right")
CSS = """
window.test { background: #101924; color: #eaf3fa; }
.caption { color: #7ed7ce; font-weight: bold; font-size: 14px; letter-spacing: 2px; }
.title { font-weight: bold; font-size: 24px; }
.status { color: #c3d4e5; font-size: 16px; }
.meta { color: #a4b9d0; font-size: 13px; }
.dot { background: #1e344b; color: #d1e9ff; border: 2px solid #7599ba;
       border-radius: 80px; font-size: 26px; font-weight: bold; }
.dot.hit { background: #7ed7ce; border-color: #b2fbef; color: #0c2e33; }
button.finish { padding: 9px 25px; background: #253e58; border: 1px solid #51708e;
  color: #eaf3fa; border-radius: 24px; box-shadow: none; text-shadow: none; }
button.finish:active { background: #365a7b; }
"""


def desktop(env):
    names = set(env.get("XDG_CURRENT_DESKTOP", "").lower().split(":"))
    return "Denial" if "denial" in names else "GNOME" if "gnome" in names else "Wayland"


def local(env):
    return bool(os.getuid() and env.get("WAYLAND_DISPLAY") and not any(
        env.get(key) for key in ("SSH_CONNECTION", "SSH_TTY", "SSH_CLIENT")))


class Measurements:
    """Only retain which targets and gestures were recognized, never raw events."""
    def __init__(self):
        self.hits = set()
        self.drag = self.pinch = False

    def update(self, kind, touch, x=0, y=0):
        if not touch:
            return
        if kind in TARGETS:
            self.hits.add(kind)
        elif kind == "drag" and x*x + y*y >= 80**2:
            self.drag = True
        elif kind == "pinch" and 0 < x < 32 and (x >= 1.2 or x <= 0.8):
            self.pinch = True

    def report(self):
        return dict(desktop=desktop(os.environ), touch_targets=[t for t in TARGETS if t in self.hits],
                    drag=self.drag, pinch=self.pinch,
                    all_gestures_observed=len(self.hits) == len(TARGETS) and self.drag and self.pinch)


def load_gtk():
    store = Path("/nix/store")
    modules = [store / p / "lib/python3.14/site-packages" for p in PYTHON_LIBS]
    typelibs = [store / p / "lib/girepository-1.0" for p in GI_LIBS]
    if sys.version_info[:2] == (3, 14) and all(p.is_dir() for p in modules + typelibs):
        sys.path[:0] = list(map(str, modules))
        os.environ["GI_TYPELIB_PATH"] = os.pathsep.join(map(str, typelibs))
    os.environ.update(GDK_BACKEND="wayland", GSK_RENDERER="cairo")
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, GLib, Gtk
    return Gdk, GLib, Gtk


def main():
    if len(sys.argv) != 1 or not local(os.environ):
        sys.exit("在平板本地的 GNOME 或 Denial 终端里用普通用户运行，无需 sudo。")
    try:
        Gdk, GLib, Gtk = load_gtk()
    except (ImportError, OSError, ValueError) as error:
        sys.exit(f"当前系统缺少兼容的 GTK 4 或 Python 绑定。{error}")
    if not Gtk.init_check() or not Gdk.Display.get_default():
        sys.exit("无法连接到当前 Wayland 桌面。")
    loop = GLib.MainLoop()
    state = Measurements()
    win = Gtk.Window(title="触控检查 · YLP-W00")
    win.add_css_class("test")
    win.set_default_size(800, 560)
    win.set_decorated(False)
    style = Gtk.CssProvider()
    style.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(win.get_display(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    area = Gtk.Overlay()
    area.set_child(Gtk.Box())
    win.set_child(area)
    A = Gtk.Align

    def position(widget, horiz, vert, margin=0):
        widget.set_halign(horiz)
        widget.set_valign(vert)
        widget.set_margin_top(margin)
        widget.set_margin_bottom(margin)
        widget.set_margin_start(margin)
        widget.set_margin_end(margin)
        area.add_overlay(widget)

    def line(parent, text, css):
        label = Gtk.Label(label=text)
        label.add_css_class(css)
        parent.append(label)
        return label

    header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    position(header, A.CENTER, A.START, 25)
    line(header, "YLP-W00   /   " + desktop(os.environ), "caption")
    line(header, "用手指点亮五个圆点", "title")
    line(header, "再在空白处单指拖动、双指捏合或张开", "status")
    footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
    position(footer, A.CENTER, A.END, 22)
    result = line(footer, "", "status")
    done = Gtk.Button(label="完成并退出")
    done.add_css_class("finish")
    done.set_halign(A.CENTER)
    footer.append(done)
    timer = line(footer, "", "meta")

    def status():
        drag = "通过" if state.drag else "待测"
        pinch = "通过" if state.pinch else "待测"
        result.set_label(f"点按 {len(state.hits)}/5     单指拖动 {drag}     双指缩放 {pinch}")

    def direct(gesture):
        dev = gesture.get_current_event_device()
        return dev is not None and dev.get_source() == Gdk.InputSource.TOUCHSCREEN

    def pressed(gesture, count, x, y, name, dot):
        state.update(name, direct(gesture))
        if name in state.hits:
            dot.add_css_class("hit")
            dot.set_label("✓")
        status()

    for n, (h, v) in enumerate(((A.START,A.START), (A.END,A.START), (A.CENTER,A.CENTER),
                                (A.START,A.END), (A.END,A.END))):
        dot = Gtk.Label(label=str(n + 1))
        dot.add_css_class("dot")
        dot.set_size_request(84, 84)
        position(dot, h, v, 18)
        tap = Gtk.GestureClick()
        tap.set_touch_only(True)
        tap.connect("pressed", pressed, TARGETS[n], dot)
        dot.add_controller(tap)

    def drag_update(gesture, x, y):
        if not state.drag:
            state.update("drag", direct(gesture), x, y)
            status()

    def scale_changed(gesture, scale):
        if not state.pinch:
            state.update("pinch", direct(gesture), scale)
            status()

    drag = Gtk.GestureDrag()
    drag.set_touch_only(True)
    drag.connect("drag-update", drag_update)
    zoom = Gtk.GestureZoom()
    zoom.connect("scale-changed", scale_changed)
    for gesture in (drag, zoom):
        gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        area.add_controller(gesture)

    end = time.monotonic() + TTL

    def tick():
        left = max(0, int(end - time.monotonic() + .99))
        timer.set_label(f"仅检查本窗口内的触摸  ·  {left} 秒后关闭")
        if not left:
            loop.quit()
        return bool(left)

    def key_press(controller, key, code, mods):
        if key == Gdk.KEY_Escape:
            loop.quit()
            return True
        return False

    keys = Gtk.EventControllerKey()
    keys.connect("key-pressed", key_press)
    win.add_controller(keys)
    done.connect("clicked", lambda *_: loop.quit())
    win.connect("close-request", lambda *_: loop.quit() or True)
    status()
    tick()
    GLib.timeout_add_seconds(1, tick)
    win.fullscreen()
    win.present()
    try:
        loop.run()
    finally:
        win.destroy()
        print(json.dumps(state.report(), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
