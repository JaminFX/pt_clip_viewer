"""Verify single-pass drawer layout, actual window bounds and retained edits."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pt_clip_viewer as viewer
from window_geometry import current_bounds


def settle_drawer(app):
    app.update()


def run_drawer_checks(app):
    app.update()
    if not app._edit_mode or app._drawer_extent != 370:
        raise RuntimeError("Initial drawer must be fully open")
    slot = app._slots[0]
    original = slot["label"].get(), list(slot["clips"])
    slot["label"].set("收放状态保留")
    slot["clips"][:] = ["00:00:01:00-00:00:02:00"]
    children = tuple(app._drawer.winfo_children())
    try:
        open_width = app._content.winfo_width()
        open_bounds = current_bounds(app)
        closed_width = max(app.minsize()[0], open_bounds[0] - 370)
        with patch.object(app, "geometry", wraps=app.geometry) as geometry:
            app.edit_mode_btn.invoke()
            settle_drawer(app)
            requests = [call.args[0] for call in geometry.call_args_list if call.args]
        if len(requests) != 1:
            raise RuntimeError(f"Closing must request exactly one resize, got {len(requests)}")
        if app._drawer_host.winfo_ismapped() or app._drawer_extent != 0:
            raise RuntimeError("Closed drawer still occupies visible space")
        if current_bounds(app) != (closed_width, *open_bounds[1:]):
            raise RuntimeError("Closing must narrow the window while keeping height and position")
        if open_bounds[0] - closed_width == 370 and abs(app._content.winfo_width() - open_width) > 2:
            raise RuntimeError("Closing stretched the clip table instead of folding the window")
        with patch.object(app, "geometry", wraps=app.geometry) as geometry:
            app.edit_mode_btn.invoke()
            settle_drawer(app)
            requests = [call.args[0] for call in geometry.call_args_list if call.args]
        if len(requests) != 1:
            raise RuntimeError(f"Opening must request exactly one resize, got {len(requests)}")
        if current_bounds(app) != open_bounds or not app._drawer_host.winfo_ismapped():
            raise RuntimeError("Opening did not restore the original window and drawer")
        for _ in range(10):
            app.edit_mode_btn.invoke()
        settle_drawer(app)
        if not app._edit_mode or current_bounds(app) != open_bounds:
            raise RuntimeError("Rapid clicks changed the original window size")
        if slot["label"].get() != "收放状态保留" or slot["clips"] != ["00:00:01:00-00:00:02:00"]:
            raise RuntimeError("Drawer switching changed group names or timecodes")
        if tuple(app._drawer.winfo_children()) != children:
            raise RuntimeError("Drawer switching rebuilt the editor widgets")
    finally:
        slot["label"].set(original[0])
        slot["clips"][:] = original[1]
    print("PASS: one resize per switch, original-style window folding, rapid clicks and retained edits.")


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

    def test_production_drawer_switch(self):
        run_drawer_checks(self.app())

    def test_switch_does_not_schedule_animation_timers(self):
        app = self.app()
        with patch.object(app, 'after', wraps=app.after) as after:
            app._toggle_edit_mode()
            app._toggle_edit_mode()
        self.assertEqual(after.call_count, 0)
        self.assertFalse(app._drawer_layout_active)

    def test_small_window_keeps_open_drawer_visible(self):
        app = self.app()
        app.geometry("960x600+20+20")
        app.update()
        self.assertTrue(app._drawer_host.winfo_ismapped())
        self.assertEqual(app._drawer_host.winfo_width(), 370)
        app._toggle_edit_mode()
        settle_drawer(app)
        self.assertEqual(app.winfo_width(), 960)
        app._toggle_edit_mode()
        settle_drawer(app)
        self.assertEqual(app.winfo_width(), 960)

    def test_quitting_folded_restores_expanded_width_on_next_start(self):
        app = viewer.App(open_dialog=False, remember_window=True)
        self.addCleanup(app.destroy)
        app.update()
        expanded = current_bounds(app)
        app._toggle_edit_mode()
        settle_drawer(app)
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
        settle_drawer(app)
        width, height, x, y = current_bounds(app)
        app.geometry(viewer.geometry_string((width + 20, height, x, y)))
        app.update()
        fitted = viewer.choose_bounds((width + 20 + app._drawer_hidden_width, height, x, y),
                                      viewer.workareas(app))
        expected = (fitted[0], height, fitted[2], y)
        app._toggle_edit_mode()
        settle_drawer(app)
        self.assertEqual(current_bounds(app), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
