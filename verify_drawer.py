"""Exercise real Tk drawer frames, reversals, layout and retained edit state."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import pt_clip_viewer as viewer
from window_geometry import current_bounds


def wait_animation(app, window_samples=None):
    done = tk.BooleanVar(app, False)
    deadline = perf_counter() + 3
    samples = []

    def sample():
        app.update_idletasks()
        samples.append(app._drawer_extent)
        if window_samples is not None:
            window_samples.append(current_bounds(app))
        if app._drawer_after is None:
            done.set(True)
        elif perf_counter() >= deadline:
            done.set(True)
        else:
            app.after(8, sample)

    sample()
    if not done.get():
        app.wait_variable(done)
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
        open_bounds = current_bounds(app)
        closed_width = max(app.minsize()[0], open_bounds[0] - 370)
        window_samples = []
        app.edit_mode_btn.invoke()
        if app._drawer_after is None or app._drawer_extent == 0:
            raise RuntimeError("Closing snapped shut without scheduling animation")
        closing = wait_animation(app, window_samples)
        if not any(0 < width < 370 for width in closing) or closing != sorted(closing, reverse=True):
            raise RuntimeError("Closing did not pass smoothly through intermediate widths")
        if app._drawer_host.winfo_ismapped() or app._drawer_extent != 0:
            raise RuntimeError("Closed drawer still occupies visible space")
        if current_bounds(app) != (closed_width, *open_bounds[1:]):
            raise RuntimeError("Closing must narrow the whole window while keeping height and position")
        actual_widths = [bounds[0] for bounds in window_samples]
        if actual_widths != sorted(actual_widths, reverse=True):
            raise RuntimeError("Window's right edge did not move left monotonically")
        if open_bounds[0] - closed_width == 370 and abs(app._content.winfo_width() - open_width) > 2:
            raise RuntimeError("Closing stretched the clip table instead of folding the window")
        app.edit_mode_btn.invoke()
        opening = wait_animation(app)
        if not any(0 < width < 370 for width in opening) or opening != sorted(opening):
            raise RuntimeError("Opening did not animate through intermediate widths")
        if not app._drawer_host.winfo_ismapped() or app._drawer.winfo_width() != 360:
            raise RuntimeError("Open drawer layout is incorrect")
        if current_bounds(app) != open_bounds:
            raise RuntimeError("Reopening must restore the original window size and position")
        # Reverse a running animation, then rapidly click again. Exactly one
        # timer should remain, and the latest button state must win.
        open_x = app._drawer.winfo_rootx()
        app.edit_mode_btn.invoke()
        wait_ms(app, 65)
        middle = app._drawer_extent
        if not 0 < middle < 370:
            raise RuntimeError("Drawer did not reach a reversible intermediate position")
        if open_bounds[0] > closed_width and app.winfo_width() >= open_bounds[0]:
            raise RuntimeError("Closing must move the window's right edge to the left")
        app.edit_mode_btn.invoke()
        if abs(app._drawer_extent - middle) > 5:
            raise RuntimeError("Reversal jumped to an endpoint")
        for _ in range(8):
            app.edit_mode_btn.invoke()
        wait_animation(app)
        if not app._edit_mode or app._drawer_extent != 370:
            raise RuntimeError("Rapid clicks left an incorrect final drawer state")
        if app._drawer.winfo_rootx() != open_x or current_bounds(app) != open_bounds:
            raise RuntimeError("Reversal did not restore the original window and drawer position")
        if slot["label"].get() != "动画状态保留" or slot["clips"] != ["00:00:01:00-00:00:02:00"]:
            raise RuntimeError("Animation changed group names or timecodes")
        if tuple(app._drawer.winfo_children()) != children:
            raise RuntimeError("Animation rebuilt the editor widgets")
    finally:
        slot["label"].set(original[0])
        slot["clips"][:] = original[1]
    print("PASS: whole-window folding/restoration, fixed position, reversal, rapid clicks and retained edits.")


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
        app._toggle_edit_mode()
        wait_animation(app)
        self.assertEqual(app.winfo_width(), 960)
        app._toggle_edit_mode()
        wait_animation(app)
        self.assertEqual(app.winfo_width(), 960)

    def test_quitting_folded_restores_expanded_width_on_next_start(self):
        app = viewer.App(open_dialog=False, remember_window=True)
        self.addCleanup(app.destroy)
        app.update()
        expanded = current_bounds(app)
        app._toggle_edit_mode()
        wait_animation(app)
        app.destroy()
        self.assertEqual(viewer.load_config().getint("window", "width"), expanded[0])
        reopened = viewer.App(open_dialog=False, remember_window=True)
        self.addCleanup(reopened.destroy)
        reopened.update()
        self.assertTrue(reopened._edit_mode)
        self.assertEqual(reopened.winfo_width(), expanded[0])

    def test_manual_resize_while_folded_is_retained_when_opening(self):
        app = self.app()
        app._toggle_edit_mode()
        wait_animation(app)
        width, height, x, y = current_bounds(app)
        app.geometry(viewer.geometry_string((width + 20, height, x, y)))
        app.update()
        fitted = viewer.choose_bounds((width + 20 + app._drawer_hidden_width, height, x, y),
                                      viewer.workareas(app))
        expected = (fitted[0], height, fitted[2], y)
        app._toggle_edit_mode()
        wait_animation(app)
        self.assertEqual(current_bounds(app), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
