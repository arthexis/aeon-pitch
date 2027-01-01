import os
import sys
import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from aeon_pitch import __main__, ui
from aeon_pitch.score import Event, Span


@unittest.skipUnless(sys.platform == "win32" or os.environ.get("DISPLAY"), "requires desktop")
class DesktopTest(unittest.TestCase):
    def test_entrypoint(self):
        with patch.object(tk.Tk, "mainloop", lambda root: (root.update(), root.destroy())):
            self.assertEqual(__main__.main([]), 0)

    @patch("aeon_pitch.ui.messagebox.showerror")
    def test_editor(self, error):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        app = ui.Editor(root, ui.Settings(120))
        self.addCleanup(app.worker.shutdown)
        root.update()
        self.assertIsNone(app.recorder.stream)
        with patch.object(ui.filedialog, "askopenfilename", return_value="fixture.wav"), \
             patch.object(ui.audio, "transcribe", return_value=[Event(0, .5, 60)]):
            app.load.invoke()
            self.wait(root, app)
        app.select(0)
        root.update()
        app.pitch.set("F#4")
        app.replace.invoke()
        root.update()
        self.assertEqual(app.notes, [Span(0, 4, 66)])
        with TemporaryDirectory() as folder:
            dest = Path(folder)/"out.musicxml"
            with patch.object(ui.filedialog, "asksaveasfilename", return_value=str(dest)):
                app.xml.invoke()
            self.assertTrue(dest.exists())
        app.remove.invoke()
        self.assertEqual(app.notes, [])
        device = MagicMock()
        device.query_devices.return_value = {"default_samplerate": 16000}
        with patch.dict(sys.modules, sounddevice=device), \
             patch.object(ui.messagebox, "askyesno", return_value=True), \
             patch.object(ui.audio, "transcribe_capture", return_value=[Event(0, .5, 62)]):
            app.record.invoke()
            self.assertTrue(app.busy)
            import numpy as np
            device.InputStream.call_args.kwargs["callback"](np.zeros((8000, 1)), 8000, None, False)
            app.stop.invoke()
            self.wait(root, app)
        self.assertEqual(app.notes, [Span(0, 4, 62)])
        error.assert_not_called()

    def open_collision(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        app = ui.Editor(root, ui.Settings(120))
        self.addCleanup(app.worker.shutdown)
        root.update()
        events = [Event(.14, .30, 57, .52), Event(.34, .55, 64, .57)]
        with patch.object(ui.filedialog, "askopenfilename", return_value="fixture.wav"), \
             patch.object(ui.audio, "transcribe", return_value=events):
            app.load.invoke()
            self.wait(root, app)
        root.update()
        self.assertTrue(app.notice.winfo_ismapped())
        self.assertIn("1 ataque oculto", app.notice.cget("text"))
        self.assertEqual(app.notes, [Span(2, 4, 64)])
        self.assertTrue(app.undo_button.instate(["disabled"]))
        app.select(0)
        root.update()
        return root, app

    @patch("aeon_pitch.ui.messagebox.showerror")
    def test_collision_cancel_then_undo_on_finer_grid(self, error):
        root, app = self.open_collision()
        original = list(app.events)
        app.pitch.set("F4")
        with patch.object(ui.messagebox, "askyesno", side_effect=[False, True]) as confirm:
            app.replace.invoke()
            root.update()
            self.assertEqual(app.events, original)
            self.assertTrue(app.undo_button.instate(["disabled"]))
            self.assertEqual(confirm.call_args.kwargs["default"], "no")
            app.replace.invoke()
            root.update()
            self.assertEqual(confirm.call_count, 2)
        self.assertEqual(app.notes, [Span(2, 4, 65)])
        self.assertEqual(app.notice.cget("text"), "")
        self.assertTrue(app.undo_button.instate(["!disabled"]))
        app.grid.set("16")
        app.apply.invoke()
        root.update()
        app.undo_button.invoke()
        root.update()
        self.assertEqual(app.events, original)
        self.assertEqual(app.notes, [Span(1, 2, 57), Span(3, 4, 64)])
        self.assertEqual(len(app.listing.get_children()), 2)
        self.assertTrue(app.undo_button.instate(["disabled"]))
        self.assertEqual(app.notice.cget("text"), "")
        self.assertIsNone(app.recorder.stream)
        error.assert_not_called()

    @patch("aeon_pitch.ui.messagebox.askyesno", return_value=True)
    @patch("aeon_pitch.ui.messagebox.showerror")
    def test_undo_only_resets_after_successful_import(self, error, confirm):
        root, app = self.open_collision()
        app.remove.invoke()
        root.update()
        self.assertEqual(app.notes, [])
        self.assertTrue(app.undo_button.instate(["!disabled"]))
        takes = [ValueError("Audio inválido"), [Event(0, .5, 60)]]
        with patch.object(ui.filedialog, "askopenfilename", return_value="fixture.wav"), \
             patch.object(ui.audio, "transcribe", side_effect=takes):
            app.load.invoke()
            self.wait(root, app)
            error.assert_called_once()
            self.assertTrue(app.undo_button.instate(["!disabled"]))
            app.load.invoke()
            self.wait(root, app)
        root.update()
        self.assertTrue(app.undo_button.instate(["disabled"]))
        app.undo_button.invoke()
        self.assertEqual(app.notes, [Span(0, 4, 60)])
        self.assertEqual(confirm.call_count, 3)
        self.assertIsNone(app.recorder.stream)

    @patch("aeon_pitch.ui.messagebox.showerror")
    def test_missing_microphone_keeps_import_available(self, error):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        app = ui.Editor(root, ui.Settings(120))
        self.addCleanup(app.worker.shutdown)
        with patch.object(app.recorder, "start", side_effect=OSError("No device")):
            app.record.invoke()
        self.assertIn("permisos de micrófono", error.call_args.args[1])
        self.assertTrue(app.load.instate(["!disabled"]))
        self.assertIsNone(app.recorder.stream)

    def wait(self, root, app):
        import time
        deadline = time.monotonic() + 5
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(.01)
        self.assertFalse(app.busy)
