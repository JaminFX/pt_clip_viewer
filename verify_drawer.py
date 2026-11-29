"""Exercise real Tk drawer frames, reversals, layout and retained edit state."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import pt_clip_viewer as viewer


def wait_animation(app):
    done = tk.BooleanVar(app, False)
    deadline = perf_counter() + 3
    samples = []

    def sample():
        app.update_idletasks()
        samples.append(app._drawer_extent)
        if app._drawer_after is None:
            done.set(True)
        elif perf_counter() >= deadline:
            done.set(True)
        else:
            app.after(8, sample)

    sample()
    app.wait_variable(done) if not done.get() else None
    if app._drawer_after is not None:
        raise RuntimeError("Drawer animation did not settle")
    app.update()
    return samples


def wait_ms(app, milliseconds):
    done = tk.BooleanVar(app, False)
    app.after(milliseconds, lambda: done.set(True))
    app.wait_variable(done)


def run_drawer_checks(app):
    app.update()
    if not app._edit_mode or app._drawer_extent != 370 or app._drawer_after is not None:
        raise RuntimeError("Initial drawer must be fully open without a startup animation")
    slot = app._slots[0]
    original = slot["label"].get(), list(slot["clips"])
    slot["label"].set("动画状态保留")
    slot["clips"][:] = ["00:00:01:00-00:00:02:00"]
    children = tuple(app._drawer.winfo_children())
    try:
        open_width = app._content.winfo_width()
        app.edit_mode_btn.invoke()
        if app._drawer_after is None or app._drawer_extent == 0:
            raise RuntimeError("Closing snapped shut without scheduling animation")
        closing = wait_animation(app)
        if not any(0 < width < 370 for width in closing) or closing != sorted(closing, reverse=True):
            raise RuntimeError("Closing did not pass smoothly through intermediate widths")
        if app._drawer_host.winfo_ismapped() or app._drawer_extent != 0:
            raise RuntimeError("Closed drawer still occupies visible space")
        if app._content.winfo_width() <= open_width + 300:
            raise RuntimeError("Closing drawer did not release its space to the clip table")
        app.edit_mode_btn.invoke()
        opening = wait_animation(app)
        if not any(0 < width < 370 for width in opening) or opening != sorted(opening):
            raise RuntimeError("Opening did not animate through intermediate widths")
        if not app._drawer_host.winfo_ismapped() or app._drawer.winfo_width() != 360:
            raise RuntimeError("Open drawer layout is incorrect")
        # Reverse a running animation, then rapidly click again. Exactly one
        # timer should remain, and the latest button state must win.
        open_x = app._drawer.winfo_rootx()
        host_x = app._drawer_host.winfo_rootx()
        app.edit_mode_btn.invoke()
        wait_ms(app, 65)
        middle = app._drawer_extent
        if not 0 < middle < 370:
            raise RuntimeError("Drawer did not reach a reversible intermediate position")
        if app._drawer.winfo_rootx() >= open_x - 10:
            raise RuntimeError("Closing must move the drawer right-to-left")
        if app._drawer_host.winfo_rootx() != host_x:
            raise RuntimeError("Closing moved the clipping frame instead of sliding the drawer left")
        app.edit_mode_btn.invoke()
        if abs(app._drawer_extent - middle) > 5:
            raise RuntimeError("Reversal jumped to an endpoint")
        for _ in range(8):
            app.edit_mode_btn.invoke()
        wait_animation(app)
        if not app._edit_mode or app._drawer_extent != 370:
            raise RuntimeError("Rapid clicks left an incorrect final drawer state")
        if app._drawer.winfo_rootx() != open_x:
            raise RuntimeError("Opening did not slide the drawer back to its original position")
        if slot["label"].get() != "动画状态保留" or slot["clips"] != ["00:00:01:00-00:00:02:00"]:
            raise RuntimeError("Animation changed group names or timecodes")
        if tuple(app._drawer.winfo_children()) != children:
            raise RuntimeError("Animation rebuilt the editor widgets")
    finally:
        slot["label"].set(original[0])
        slot["clips"][:] = original[1]
    print("PASS: animated drawer open/close, mid-flight reversal, rapid clicks and retained edits.")


class DrawerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / "prefs.ini"
        for name in ("_get_config_path", "legacy_config_path"):
            patcher = patch.object(viewer, name, return_value=path)
            patcher.start()
            self.addCleanup(patcher.stop)

    def app(self):
        app = viewer.App(open_dialog=False, remember_window=False)
        app.geometry("1400x800+20+20")
        self.addCleanup(app.destroy)
        app.update()
        return app

    def test_production_drawer_animation(self):
        run_drawer_checks(self.app())

    def test_destroy_during_animation_cancels_timer(self):
        app = self.app()
        errors = []
        app.report_callback_exception = lambda *args: errors.append(args)
        app._toggle_edit_mode()
        self.assertIsNotNone(app._drawer_after)
        app.destroy()
        self.assertIsNone(app._drawer_after)
        self.assertEqual(errors, [])

    def test_small_window_keeps_open_drawer_visible(self):
        app = self.app()
        app.geometry("960x600+20+20")
        app.update()
        self.assertTrue(app._drawer_host.winfo_ismapped())
        self.assertEqual(app._drawer_host.winfo_width(), 370)


if __name__ == "__main__":
    unittest.main(verbosity=2)
