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

    def wait(self, root, app):
        import time
        deadline = time.monotonic() + 5
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(.01)
        self.assertFalse(app.busy)
