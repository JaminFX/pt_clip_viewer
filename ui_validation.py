"""Exercise visible button states and export main/settings/about screenshots."""
import importlib
import subprocess
import sys
import tempfile
from pathlib import Path

from ui_widgets import ActionButton


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def button_pointer_event(button, target, sequence):
    """Generate a pointer event at a point shared by target and its canvas.

    A fixed label-local (2, 2) may be clipped outside a narrow button. Supply
    screen coordinates explicitly, including on Aqua's synthetic Leave events.
    """
    button.update_idletasks()
    if not button.winfo_ismapped() or not target.winfo_ismapped():
        raise RuntimeError(f"Pointer test target is not visible: {button.cget('text')}")
    left = max(button.winfo_rootx(), target.winfo_rootx())
    top = max(button.winfo_rooty(), target.winfo_rooty())
    right = min(button.winfo_rootx() + button.winfo_width(), target.winfo_rootx() + target.winfo_width())
    bottom = min(button.winfo_rooty() + button.winfo_height(), target.winfo_rooty() + target.winfo_height())
    if left >= right or top >= bottom:
        raise RuntimeError(f"Pointer test label is clipped: {button.cget('text')}")
    rootx, rooty = (left + right) // 2, (top + bottom) // 2
    target.event_generate(sequence, x=rootx-target.winfo_rootx(), y=rooty-target.winfo_rooty(),
                          rootx=rootx, rooty=rooty)


def capture(widget, path):
    widget.update()
    widget.attributes("-topmost", True)
    widget.lift()
    widget.update()
    # Let the desktop compositor present the newly raised window.
    import tkinter as tk
    presented = tk.BooleanVar(widget, value=False)
    widget.after(400, lambda: presented.set(True))
    widget.wait_variable(presented)
    bbox = (widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width(), widget.winfo_height())
    if sys.platform == "darwin":
        region = ",".join(str(value) for value in bbox)
        subprocess.run(["/usr/sbin/screencapture", "-x", "-R"+region, str(path)], check=True, timeout=15)
    elif sys.platform == "win32":
        grab = importlib.import_module("PIL.ImageGrab").grab
        x, y, w, h = bbox
        grab(bbox=(x, y, x+w, y+h)).save(path)
    if not path.is_file():
        raise RuntimeError(f"Screenshot was not produced: {path}")
    widget.attributes("-topmost", False)


def run_visual_checks(App, output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    from verify_preferences import run_packaged_preference_checks
    run_packaged_preference_checks(App)
    app = App(open_dialog=False, remember_window=False)
    try:
        width = max(960, min(1400, app.winfo_screenwidth()-40))
        height = max(600, min(820, app.winfo_screenheight()-100))
        app.geometry(f"{width}x{height}+20+30")
        from verify_drawer import run_drawer_checks
        run_drawer_checks(app)
        from verify_imports import run_import_checks
        run_import_checks(app)
        from verify_plugins import run_plugin_checks
        run_plugin_checks(app)
        from verify_scrolling import run_scroll_checks
        run_scroll_checks(app)
        from verify_duplicates import run_duplicate_checks
        run_duplicate_checks(app)
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "Lucide_UI_Demo.txt"
            lines = []
            for name in ("Reading 朗诵", "Answer 回答", "Pickup 补录"):
                lines.append(f"TRACK NAME: {name}")
                for i in range(1, 25):
                    minute, second = divmod(i*3, 60)
                    lines.append(f"1 {i} {name} / Clip {i:02}  00:{minute:02}:{second:02}:00 00:{minute:02}:{second+1:02}:12 00:00:01:12")
            sample.write_text("\n".join(lines)+"\n", encoding="utf-8")
            app._load_path(str(sample))
            app._select_view(0)
            app.update()
            slot = app._slot_widgets[0]
            app._slot_add_current(slot["data"], slot["listbox"])
            app.update()
            buttons = [w for w in descendants(app) if isinstance(w, ActionButton)]
            if not (len(buttons) >= 20):
                raise RuntimeError('Release validation failed')
            if not (all(w._text_label.winfo_class() == "Label" for w in buttons)):
                raise RuntimeError('Release validation failed')
            if not (all(w._check_photo.width() == 18 for w in descendants(app) if hasattr(w, "_check_photo"))):
                raise RuntimeError('Release validation failed')
            if not (not [w for w in descendants(app) if w.winfo_class() == "Button"]):
                raise RuntimeError('Release validation failed')
            if not (slot["undo_btn"].cget("state") == "normal"):
                raise RuntimeError('Release validation failed')
            if not (slot["redo_btn"].cget("state") == "disabled"):
                raise RuntimeError('Release validation failed')
            count = len(slot["data"]["clips"])
            slot["undo_btn"].invoke()
            if not (slot["data"]["clips"] == []):
                raise RuntimeError('Release validation failed')
            slot["redo_btn"].invoke()
            if not (len(slot["data"]["clips"]) == count):
                raise RuntimeError('Release validation failed')
            triggered = []
            original = slot["redo_btn"].cget("command")
            slot["redo_btn"].config(command=lambda: triggered.append(1))
            slot["redo_btn"].invoke()
            if not (not triggered):
                raise RuntimeError("Disabled button invoked a command")
            button_pointer_event(slot["redo_btn"], slot["redo_btn"]._text_label, "<ButtonPress-1>")
            button_pointer_event(slot["redo_btn"], slot["redo_btn"]._text_label, "<ButtonRelease-1>")
            if not (not triggered):
                raise RuntimeError("Disabled label invoked a command")
            slot["redo_btn"].config(command=original)
            app.clipboard_clear()
            app.clipboard_append("Pointer event probe")
            button_pointer_event(app.copy_single_btn, app.copy_single_btn._text_label, "<ButtonPress-1>")
            button_pointer_event(app.copy_single_btn, app.copy_single_btn, "<Leave>")
            button_pointer_event(app.copy_single_btn, app.copy_single_btn._text_label, "<ButtonRelease-1>")
            if not ("00:00:03:00-00:00:04:12" in app.clipboard_get()):
                raise RuntimeError('Native label click did not copy the expected track range')
            if not (app.copy_single_btn._icon == "check"):
                raise RuntimeError('Release validation failed')
            app.copy_single_btn.focus_set()
            capture(app, output / "main.png")
            app._show_settings()
            app.update()
            dialogs = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]
            if not (dialogs):
                raise RuntimeError('Release validation failed')
            capture(dialogs[-1], output / "settings.png")
            dialogs[-1].destroy()
            print("PASS: rendered dark buttons; enabled/disabled commands, undo/redo, copy and dialogs.")
    finally:
        app.destroy()


if __name__ == "__main__":
    from pt_clip_viewer import App
    run_visual_checks(App, sys.argv[1])
