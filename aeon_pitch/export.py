"""Write a single voice to standard MIDI and MusicXML."""
from xml.etree import ElementTree as ET

from .score import NAMES, TYPES, symbols


def write_midi(path, notes, settings):
    from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo

    midi = MidiFile(type=0, ticks_per_beat=480)
    track = MidiTrack()
    midi.tracks.append(track)
    beats, unit = map(int, settings.meter.split("/"))
    track.append(MetaMessage("time_signature", numerator=beats, denominator=unit))
    track.append(MetaMessage("set_tempo", tempo=bpm2tempo(settings.bpm)))
    cursor = 0
    for n in notes:
        track.append(Message("note_on", note=n.pitch, velocity=84, time=120*(n.start-cursor)))
        track.append(Message("note_off", note=n.pitch, velocity=0, time=120*(n.end-n.start)))
        cursor = n.end
    midi.save(str(path))


def child(parent, tag, text=None, **attrs):
    item = ET.SubElement(parent, tag, attrs)
    if text is not None:
        item.text = str(text)
    return item


def write_xml(path, notes, settings):
    root = ET.Element("score-partwise", version="4.0")
    instrument = child(child(root, "part-list"), "score-part", id="P1")
    child(instrument, "part-name", "Melody")
    part = child(root, "part", id="P1")
    for span, _, before, after in symbols(notes, settings.bar):
        if span.start % settings.bar == 0:
            measure = child(part, "measure", number=str(1 + span.start // settings.bar))
            if not span.start:
                attrs = child(measure, "attributes")
                child(attrs, "divisions", 4)
                beats, unit = settings.meter.split("/")
                time = child(attrs, "time")
                child(time, "beats", beats)
                child(time, "beat-type", unit)
                clef = child(attrs, "clef")
                child(clef, "sign", "G")
                child(clef, "line", 2)
                direction = child(measure, "direction")
                metro = child(child(direction, "direction-type"), "metronome")
                child(metro, "beat-unit", "quarter")
                child(metro, "per-minute", settings.bpm)
                child(direction, "sound", tempo=str(settings.bpm))
        n = child(measure, "note")
        if span.pitch is None:
            child(n, "rest")
        else:
            pitch = child(n, "pitch")
            spelling = NAMES[span.pitch % 12]
            child(pitch, "step", spelling[0])
            if "#" in spelling:
                child(pitch, "alter", 1)
            child(pitch, "octave", span.pitch // 12 - 1)
        duration = span.end - span.start
        child(n, "duration", duration)
        ties = (["stop"] if before else []) + (["start"] if after else [])
        for tie in ties:
            child(n, "tie", type=tie)
        child(n, "type", TYPES[duration])
        if ties:
            notation = child(n, "notations")
            for tie in ties:
                child(notation, "tied", type=tie)
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
