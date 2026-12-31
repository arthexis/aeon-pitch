import sysconfig
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch
from xml.etree import ElementTree as ET

import mido
import numpy as np
import soundfile as sf

from aeon_pitch import audio


def exercise():
    # Two isolated test tones, each followed by 400 ms of digital silence.
    t = np.arange(17640)/22050
    envelope = .4 * np.minimum(1, 20*np.minimum(t, .8-t))
    return np.concatenate([np.r_[envelope*np.sin(2*np.pi*f*t), np.zeros(8820)]
                           for f in (220, 330)])


class AudioTest(unittest.TestCase):
    def test_installed_command_and_real_onnx(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"prueba local.wav"
            sf.write(str(path), exercise(), 22050)
            command = [str(Path(sysconfig.get_path("scripts")) / ("aeon-pitch.exe" if sys.platform == "win32" else "aeon-pitch")), str(path), "--bpm", "100",
                       "--meter", "3/4", "--grid", "16", "--output", "result"]
            result = subprocess.run(command, cwd=folder, capture_output=True, timeout=180)
            self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
            midi = mido.MidiFile(Path(folder)/"result.mid")
            onsets = [m.note for m in midi.tracks[0] if m.type == "note_on"]
            self.assertIn(57, onsets)
            self.assertIn(64, onsets)
            root = ET.parse(Path(folder)/"result.musicxml")
            self.assertEqual(root.findtext(".//beats"), "3")
            self.assertTrue(root.findall(".//rest"))
            repeat = subprocess.run(command, cwd=folder, capture_output=True)
            self.assertNotEqual(repeat.returncode, 0)

    def test_capture_is_opt_in_and_capped(self):
        sd = MagicMock()
        sd.query_devices.return_value = {"default_samplerate": 100}
        sd.CallbackStop = StopIteration
        with patch.dict(sys.modules, sounddevice=sd):
            recorder = audio.Recorder()
            sd.InputStream.assert_not_called()
            recorder.start()
            callback = sd.InputStream.call_args.kwargs["callback"]
            with self.assertRaises(StopIteration):
                callback(np.zeros((6010, 1)), 6010, None, False)
            data, rate = recorder.stop()
            self.assertEqual((len(data), rate), (6000, 100))
            sd.InputStream.return_value.close.assert_called_once()
            self.assertEqual(recorder.blocks, [])

    def test_temp_removed_on_failure(self):
        with patch.object(audio, "transcribe", side_effect=ValueError) as predict:
            self.assertRaises(ValueError, audio.transcribe_capture, np.zeros(8000), 8000)
            self.assertFalse(predict.call_args.args[0].exists())

    def test_refuse_long_files(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"long.flac"
            sf.write(str(path), np.zeros(8000*61), 8000)
            self.assertRaises(ValueError, audio.transcribe, path)
