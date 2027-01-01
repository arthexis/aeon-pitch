"""Device-free tests for live metering, post-detection filtering and synthesis."""
import sys
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from aeon_pitch import audio, playback
from aeon_pitch.score import Event, Settings, Span, above_noise


class LiveTest(unittest.TestCase):
    def test_meter_uses_recorded_samples_and_catches_short_peaks(self):
        device = MagicMock()
        device.query_devices.return_value = {"default_samplerate": 1000}
        with patch.dict(sys.modules, sounddevice=device):
            recorder = audio.Recorder()
            recorder.start()
            callback = device.InputStream.call_args.kwargs["callback"]
            self.assertEqual(recorder.read().signal, "Sin muestras")

            def send(level):
                callback(np.full((100, 1), level, dtype="float32"), 100, None, False)

            send(0)
            quiet = recorder.read()
            self.assertEqual((quiet.signal, quiet.bar, quiet.rms), ("Silencio", 0, -90))
            send(.001)
            low = recorder.read()
            self.assertAlmostEqual(low.rms, -60, places=3)
            send(.5)
            high = recorder.read()
            self.assertAlmostEqual(high.rms, -6.02, places=2)
            self.assertGreater(high.bar, low.bar)
            send(0)
            decay = recorder.read()
            self.assertLess(decay.bar, high.bar)
            self.assertGreater(decay.bar, 0)
            pulse = np.zeros((100, 1), dtype="float32")
            pulse[0] = 1
            callback(pulse, 100, None, False)
            send(0)
            peak = recorder.read()
            self.assertEqual((peak.frames, peak.seconds, peak.peak), (600, .6, 0))
            self.assertAlmostEqual(peak.rms, -23.01, places=2)
            self.assertEqual(peak.signal, "Saturación")
            with patch.object(audio, "perf_counter", return_value=recorder.last_sample+1):
                stalled = recorder.read()
                self.assertEqual(stalled.signal, "Sin muestras")
                self.assertEqual(stalled.frames, 600)
            self.assertEqual(len(recorder.stop()[0]), 600)

    def test_noise_is_independent_of_model_strength(self):
        events = (Event(0, .1, 60, .9, -62), Event(.1, .2, 62, .2, -35))
        self.assertEqual(above_noise(events, -35), [events[1]])
        self.assertEqual(above_noise(events, -70), list(events))
        self.assertEqual(above_noise(events, None), list(events))
        self.assertEqual(above_noise(events, -10), [])

    def test_phase_durations_use_monotonic_clock(self):
        timing = audio.Timings(clock=iter([1, 2, 2.5, 4, 4.25]).__next__)
        timing.cold = True
        timing.phase = "Captura"
        for phase in ["Motor", "Inferencia", "Partitura", "Listo"]:
            timing.advance(phase)
        self.assertEqual(timing.times, {"Captura": 1, "Motor": .5,
                                        "Inferencia": 1.5, "Partitura": .25})
        self.assertIn("Total 3.25 s", timing.summary())


class PlaybackTest(unittest.TestCase):
    notes = [Span(2, 4, 69), Span(6, 10, 57)]

    def test_tempo_gaps_selection_and_frequency(self):
        for tempo in (60, 120):
            config = Settings(tempo)
            step = round(8000*config.seconds)
            data = np.concatenate(list(playback.blocks(self.notes, config, 8000)))
            self.assertEqual(len(data), step*10)
            self.assertFalse(data[:step*2].any())
            self.assertFalse(data[step*4:step*6].any())
            self.assertLessEqual(np.max(np.abs(data)), .181)
            selected = np.concatenate(list(playback.blocks(self.notes, config, 8000, 1)))
            np.testing.assert_array_equal(selected, data[step*6:])
            self.assertEqual((selected[0], selected[-1]), (0, 0))
            peak = np.argmax(np.abs(np.fft.rfft(selected)))
            self.assertEqual(peak*8000/len(selected), 220)

    def test_stop_cancels_after_one_block_without_opening_input(self):
        device = MagicMock()
        device.query_devices.return_value = {"default_samplerate": 48000}
        output = device.OutputStream.return_value.__enter__.return_value
        player = playback.Player()
        output.write.side_effect = lambda _: player.stop()
        with patch.dict(sys.modules, sounddevice=device):
            player.run(self.notes, Settings(), selected=0)
            player.run(self.notes, Settings())
        device.OutputStream.assert_called_once()
        device.InputStream.assert_not_called()
        output.write.assert_called_once()
        output.abort.assert_called_once()
