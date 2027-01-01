"""Synthetic onset collisions, independent of model timing and physical devices."""
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import mido
import numpy as np

from aeon_pitch import __main__, ui
from aeon_pitch.score import Event, Settings, Span, collision_notice, quantize

COARSE = Settings(120, "4/4", 8)
FINE = Settings(120, "4/4", 16)
SOURCE = (Event(.14, .30, 57, .52), Event(.34, .55, 64, .57))
BOTH = [Span(1, 2, 57), Span(3, 4, 64)]


def short_tones(lead=.14):
    """One second of mono calibration audio, 22,050 Hz, with two isolated attacks."""
    samples = np.zeros(22050)
    for onset, duration, frequency in ((lead, .16, 220), (lead+.20, .21, 330)):
        start = round(onset*22050)
        t = np.arange(int(duration*22050))/22050
        envelope = np.minimum(1, 100*np.minimum(t, duration-t))
        samples[start:start+len(t)] = .5*np.sin(2*np.pi*frequency*t)*envelope
    return samples


class CollisionTest(unittest.TestCase):
    def test_grid_round_trip(self):
        for source in [SOURCE, SOURCE[::-1]]:
            notes = quantize(source, COARSE)
            self.assertEqual(notes, [Span(2, 4, 64)])
            self.assertIn("1 ataque oculto", collision_notice(source, notes, COARSE))
            self.assertEqual(quantize(source, FINE), BOTH)
            self.assertFalse(collision_notice(source, BOTH, FINE))

    def test_fine_grid_can_still_hide_attacks(self):
        events = [Event(t, .4, 60) for t in (.13, .14, .15)]
        notice = collision_notice(events, quantize(events, FINE), FINE)
        self.assertIn("2 ataques ocultos", notice)
        self.assertNotIn("más fina", notice)

    def test_cli_warns_only_when_omitting_an_onset(self):
        with TemporaryDirectory() as folder, patch.object(__main__, "transcribe", return_value=SOURCE):
            for grid, expected in ((8, [64]), (16, [57, 64])):
                out = Path(folder) / str(grid)
                with patch("sys.stderr", new_callable=io.StringIO) as err:
                    self.assertEqual(__main__.main(["test.wav", "--bpm", "120", "--grid",
                                                    str(grid), "--output", str(out)]), 0)
                self.assertEqual("ataque oculto" in err.getvalue(), grid == 8)
                track = mido.MidiFile(out.with_suffix(".mid")).tracks[0]
                self.assertEqual([m.note for m in track if m.type == "note_on"], expected)


class HeadlessEditorTest(unittest.TestCase):
    def setUp(self):
        # Exercise the actual editor callbacks without a desktop or sound device.
        with patch.object(ui, "tk") as fake_tk, patch.object(ui, "ttk"):
            fake_tk.StringVar.side_effect = lambda **kw: MagicMock()
            self.app = ui.Editor(MagicMock(), COARSE)
        self.addCleanup(self.app.worker.shutdown)
        self.app.events = list(SOURCE)
        self.app.listing.selection.return_value = ("0",)
        self.app.pitch.get.return_value = "F4"
        self.app.length.get.return_value = "1"
        self.app.start.get.return_value = "1"
        self.app.refresh()

    @patch("aeon_pitch.ui.messagebox.askyesno", return_value=False)
    def test_cancel_preserves_the_take(self, confirm):
        self.app.change("remove")
        confirm.assert_called_once()
        self.assertEqual(confirm.call_args.kwargs["default"], "no")
        self.assertEqual(self.app.events, list(SOURCE))
        self.assertFalse(self.app.history)
        self.assertFalse(self.app.dirty)

    @patch("aeon_pitch.ui.messagebox.askyesno", return_value=True)
    def test_undo_restores_original_timing_on_current_grid(self, confirm):
        for action in ("replace", "add", "remove"):
            with self.subTest(action=action):
                self.app.settings = COARSE
                self.app.refresh()
                self.app.start.get.return_value = "3" if action == "add" else "1"
                self.app.change(action)
                self.assertEqual(len(self.app.history), 1)
                self.app.settings = FINE
                self.app.refresh()
                self.app.undo()
                self.assertEqual(self.app.notes, BOTH)
                self.assertEqual(self.app.events, list(SOURCE))
                self.assertFalse(self.app.history)
        self.assertEqual(confirm.call_count, 3)

    @patch("aeon_pitch.ui.messagebox.askyesno")
    @patch("aeon_pitch.ui.messagebox.showerror")
    def test_invalid_edit_does_not_prompt_or_change_history(self, error, confirm):
        self.app.change("add")  # overlaps the visible onset
        error.assert_called_once()
        confirm.assert_not_called()
        self.assertFalse(self.app.history)
        self.assertEqual(self.app.events, list(SOURCE))

    @patch("aeon_pitch.ui.messagebox.askyesno", return_value=True)
    def test_successful_new_take_clears_undo(self, confirm):
        self.app.change("remove")
        self.app.worker.shutdown()
        self.app.worker = MagicMock()
        future = self.app.worker.submit.return_value
        future.done.return_value = True
        future.result.return_value = [Event(0, .5, 60)]
        self.app.analyze(lambda: None)
        self.assertFalse(self.app.history)
        self.app.undo()
        self.assertEqual(self.app.notes, [Span(0, 4, 60)])
