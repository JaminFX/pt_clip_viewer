"""Replacement/overlay imports, deduplication and editor reset preferences."""
import copy
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pt_clip_viewer as viewer
from session_import import merge_exports
from ui_widgets import ActionButton

A = "00:00:01:00-00:00:02:00"


def clip(start, end, name="Clip", event="1"):
    return {"event": event, "name": name, "start": start, "end": end, "duration": "00:00:01:00"}


def export_text(track, ranges):
    return f"TRACK NAME:\t{track}\n" + "".join(
        f"1\t{i}\tClip {i}\t{start}\t{end}\t00:00:01:00\tUnmuted\n"
        for i, (start, end) in enumerate(ranges, 1))


def seed_editor(app):
    slot = app._slot_widgets[0]
    data = slot["data"]
    app._slot_restore(data, slot["listbox"], [A])
    data["undo"][:] = [[]]
    data["redo"][:] = [[A, A]]
    app._slot_refresh_ur_buttons(data)
    app._refresh_slot_action_btns(data)
    return slot


def run_import_checks(app):
    old_preference = app._clear_editor_on_open.get()
    old_slots = [(slot["label"].get(), slot["enabled"].get()) for slot in app._slots]
    with tempfile.TemporaryDirectory() as tmp, patch.object(viewer.messagebox, "showwarning") as warning:
        base = Path(tmp)
        first, second, third, broken = [base / name for name in ("First file 一.txt", "Second file 二.txt", "third.txt", "broken.txt")]
        first.write_text(export_text("Reading", [("00:00:01:00", "00:00:02:00")]), encoding="utf-8")
        second.write_text(export_text("Reading", [("00:00:01:00", "00:00:02:00"),
                                                   ("00:00:03:00", "00:00:04:00")]) +
                          export_text("Answer", [("00:00:01:00", "00:00:02:00")]), encoding="utf-8")
        third.write_text(export_text("New session", [("00:01:01:00", "00:01:02:00")]), encoding="utf-8")
        broken.write_text("not a Pro Tools export", encoding="utf-8")
        try:
            app._clear_editor_on_open.set(True)
            app._load_path(str(first))
            slot = seed_editor(app)
            label = slot["data"]["label"].get()
            app._load_path(str(third))
            data = slot["data"]
            if data["clips"] or data["undo"] or data["redo"] or slot["listbox"].size():
                raise RuntimeError("Replacement retained old group data or undo history")
            if data["label"].get() != label or slot["undo_btn"].cget("state") != "disabled":
                raise RuntimeError("Replacement changed group names or kept undo enabled")
            app._clear_editor_on_open.set(False)
            seed_editor(app)
            app._load_path(str(first))
            if data["clips"] != [A] or not data["undo"]:
                raise RuntimeError("Disabled clear preference did not retain edits")
            app._clear_editor_on_open.set(True)
            before_tracks = copy.deepcopy(app.tracks)
            with patch.object(viewer.filedialog, "askopenfilename", return_value=""):
                app.load_file()
            with patch.object(viewer.filedialog, "askopenfilenames", return_value=()):
                app.load_additive()
            app._load_path(str(broken))
            app._load_path(str(base / "missing.txt"))
            if app.tracks != before_tracks or data["clips"] != [A]:
                raise RuntimeError("Cancelled/failed imports changed the active session or edits")
            app.selected_set.clear()
            app._build_track_list()
            with patch.object(viewer.filedialog, "askopenfilenames", return_value=(str(second), str(first))):
                app.add_files_btn.invoke()
            if len(app.tracks) != 2 or [len(t["clips"]) for t in app.tracks] != [2, 1]:
                raise RuntimeError("Multi-file overlay did not merge/deduplicate tracks correctly")
            if data["clips"] != [A] or not data["undo"] or not data["redo"]:
                raise RuntimeError("Overlay must retain editor data and undo history")
            if app.selected_set != {1} or app.track_row_widgets[0][1].get() or not app.track_row_widgets[1][1].get():
                raise RuntimeError("Overlay did not preserve existing track selection")
            if len(app._source_paths) != 2 or app.view_idx != 0:
                raise RuntimeError("Overlay source count or current track changed incorrectly")
            before = copy.deepcopy(app.tracks)
            app._load_paths([str(first), str(second), str(first)], append=True)
            if app.tracks != before or len(app._source_paths) != 2:
                raise RuntimeError("Repeated imports accumulated duplicate files or clips")
            app._load_paths([str(third), str(broken)], append=True)
            if len(app.tracks) != 3 or not warning.called or data["clips"] != [A]:
                raise RuntimeError("Partial overlay did not retain valid data and report skipped files")
            app._load_path(str(third))
            if len(app.tracks) != 1 or app.tracks[0]["track_name"] != "New session" or len(app._source_paths) != 1 or data["clips"]:
                raise RuntimeError("Normal open after overlay did not replace the whole session")
            seed_editor(app)
            app._on_drop(SimpleNamespace(data=app.tk.call("list", str(first), str(second))))
            if len(app.tracks) != 3 or data["clips"] != [A]:
                raise RuntimeError("Multi-file drag-and-drop did not use additive import")
        finally:
            app._clear_editor_on_open.set(old_preference)
            app._clear_editor_data()
            for slot, (label, enabled) in zip(app._slots, old_slots):
                slot["label"].set(label)
                slot["enabled"].set(enabled)
            app.tracks, app.plugins, app.selected_set, app.view_idx = [], [], set(), None
            app._source_paths = []
            app._export_loaded = False
            app._build_track_list()
            app.tree.delete(*app.tree.get_children())
            app._set_preview("")
    print("PASS: replacement reset, retained overlay edits, multi-file deduplication, failures and drag/drop.")


class MergeTests(unittest.TestCase):
    def test_same_name_ranges_deduplicate_but_other_tracks_and_overlaps_remain(self):
        first = [{"track_name": "Reading", "clips": [clip("00:00:01:00", "00:00:02:00")]}]
        incoming = [{"track_name": "Reading", "clips": [clip("00:00:01:00", "00:00:02:00", "Renamed"),
                                                          clip("00:00:01:00", "00:00:03:00"),
                                                          clip("00:00:00:00", "00:00:01:00")]},
                    {"track_name": "Answer", "clips": [clip("00:00:01:00", "00:00:02:00")]}]
        original = copy.deepcopy((first, incoming))
        tracks, _, duplicates = merge_exports(first, [], [(incoming, [])])
        self.assertEqual([len(t["clips"]) for t in tracks], [3, 1])
        self.assertEqual(duplicates, 1)
        self.assertEqual(tracks[0]["clips"][0]["start"], "00:00:00:00")
        self.assertEqual((first, incoming), original)

    def test_local_event_numbers_do_not_remove_different_clips(self):
        exports = [([{"track_name": "Reading", "clips": [clip(f"00:00:0{i}:00", f"00:00:0{i+1}:00")]}], []) for i in (1, 3)]
        tracks, _, count = merge_exports([], [], exports)
        self.assertEqual(len(tracks[0]["clips"]), 2)
        self.assertEqual(count, 0)

    def test_plugin_format_duplicates_are_preserved_without_accumulating_exports(self):
        _, plugins, _ = merge_exports([], ["EQ", "EQ", "Trim"], [([], ["EQ", "EQ", "Verb"]), ([], ["EQ", "EQ", "Verb"])])
        self.assertEqual(plugins, ["EQ", "EQ", "Trim", "Verb"])


class ImportIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "prefs.ini"
        for name in ("_get_config_path", "legacy_config_path"):
            patcher = patch.object(viewer, name, return_value=self.path)
            patcher.start()
            self.addCleanup(patcher.stop)

    def app(self):
        app = viewer.App(open_dialog=False, remember_window=False)
        self.addCleanup(app.destroy)
        app.update()
        return app

    def test_production_imports(self):
        app = self.app()
        self.assertTrue(app._clear_editor_on_open.get())
        run_import_checks(app)

    def test_clear_preference_save_cancel_and_reopen(self):
        app = self.app()
        def children(widget):
            for child in widget.winfo_children():
                yield child
                yield from children(child)
        def dialog():
            app._show_settings()
            return next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
        win = dialog()
        next(w for w in children(win) if w.winfo_class() == "Checkbutton" and w.cget("text") == "打开新文件时清空编辑分组数据").invoke()
        next(w for w in children(win) if isinstance(w, ActionButton) and w.cget("text") == "保存并关闭").invoke()
        self.assertFalse(app._clear_editor_on_open.get())
        win = dialog()
        next(w for w in children(win) if w.winfo_class() == "Checkbutton" and w.cget("text") == "打开新文件时清空编辑分组数据").invoke()
        next(w for w in children(win) if isinstance(w, ActionButton) and w.cget("text") == "取消").invoke()
        self.assertFalse(app._clear_editor_on_open.get())
        app.destroy()
        self.assertFalse(self.app()._clear_editor_on_open.get())

    def test_invalid_saved_preference_falls_back_to_enabled(self):
        self.path.write_text("[settings]\nclear_editor_on_open=invalid\n", encoding="utf-8")
        self.assertTrue(self.app()._clear_editor_on_open.get())


if __name__ == "__main__":
    unittest.main(verbosity=2)
