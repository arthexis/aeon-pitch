import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import mido

from aeon_pitch.export import write_midi, write_xml
from aeon_pitch.score import Event, Settings, Span, edit, name, parse_pitch, quantize, symbols


class ScoreTest(unittest.TestCase):
    def test_grid_tempo_and_overlap(self):
        source = [Event(.08, .9, 60, .6), Event(.09, .5, 72, .2), Event(.52, .55, 61)]
        self.assertEqual(quantize(source, Settings(120)),
                         [Span(0, 4, 60), Span(4, 6, 61)])
        self.assertEqual(quantize(source, Settings(120, "4/4", 16))[0].start, 1)
        self.assertEqual(quantize(source, Settings(60))[1].start, 2)
        self.assertEqual(quantize([], Settings()), [])
        self.assertRaises(ValueError, Settings, 0)

    def test_edits_and_silence(self):
        settings = Settings(90, "3/4", 16)
        notes = [Span(0, 4, 60), Span(4, 8, 64)]
        for p in range(12, 128):
            self.assertEqual(parse_pitch(name(p)), p)
        self.assertRaises(ValueError, parse_pitch, "H#")
        self.assertRaises(ValueError, edit, notes, settings, None, Span(2, 6, 50))
        corrected = edit(notes, settings, 1, Span(5, 7, parse_pitch("F#4")))
        self.assertEqual(quantize(corrected, settings)[1], Span(5, 7, 66))
        muted = quantize(edit(notes, settings, 0, None), settings)
        self.assertEqual(list(symbols(muted, 12))[0][0], Span(0, 4, None))

    def test_exports_share_meter_tempo_pitch_and_ties(self):
        settings = Settings(120, "6/8", 16)
        notes = [Span(2, 18, 61), Span(20, 21, 63)]
        with TemporaryDirectory() as folder:
            xml, midi = Path(folder)/"test.musicxml", Path(folder)/"test.mid"
            write_xml(xml, notes, settings)
            write_midi(midi, notes, settings)
            track = mido.MidiFile(midi).tracks[0]
            root = ET.parse(xml)
        self.assertEqual((track[0].numerator, track[0].denominator), (6, 8))
        self.assertEqual(track[1].tempo, 500000)
        self.assertEqual([(m.type, m.note, m.time) for m in track if not m.is_meta],
                         [("note_on", 61, 240), ("note_off", 61, 1920),
                          ("note_on", 63, 240), ("note_off", 63, 120)])
        self.assertEqual(root.findtext(".//beat-type"), "8")
        self.assertEqual(root.find(".//sound").get("tempo"), "120")
        self.assertEqual(root.findtext(".//alter"), "1")
        self.assertEqual(len(root.findall(".//measure")), 2)
        for measure in root.findall(".//measure"):
            self.assertEqual(sum(int(n.text) for n in measure.findall("note/duration")), 12)
        self.assertTrue(root.findall(".//rest"))
        for tag in ["tie", "tied"]:
            starts = root.findall(f".//{tag}[@type='start']")
            self.assertGreater(len(starts), 0)
            self.assertEqual(len(starts), len(root.findall(f".//{tag}[@type='stop']")))
