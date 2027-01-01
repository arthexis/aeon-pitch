"""Bounded, mono synthesis of the user's visible score. No input device or files."""
from threading import Event


def blocks(notes, settings, rate, selected=None, size=1024):
    """Sample-accurate absolute boundaries, with short fades and silent gaps."""
    import numpy as np

    offset = 0
    if selected is not None:
        notes = [notes[selected]]
        offset = notes[0].start
    cursor = 0
    for note in notes:
        start = round((note.start-offset) * settings.seconds * rate)
        end = round((note.end-offset) * settings.seconds * rate)
        while cursor < start:
            count = min(size, start-cursor)
            yield np.zeros(count, dtype="float32")
            cursor += count
        frequency = 440 * 2 ** ((note.pitch-69)/12)
        fade = max(1, round(.005*rate))
        while cursor < end:
            stop = min(cursor+size, end)
            frames = np.arange(cursor, stop)
            ramp = np.minimum(1, np.minimum(frames-start, end-1-frames) / fade)
            wave = .18 * ramp * np.sin((frames-start)*(2*np.pi*frequency/rate))
            yield wave.astype("float32")
            cursor = stop


class Player:
    def __init__(self):
        self.cancel = Event()

    def stop(self):
        self.cancel.set()

    def run(self, notes, settings, selected=None):
        import sounddevice as sd

        if self.cancel.is_set():
            return
        rate = int(sd.query_devices(kind="output")["default_samplerate"])
        with sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency="low") as stream:
            for chunk in blocks(notes, settings, rate, selected):
                if self.cancel.is_set():
                    stream.abort()
                    return
                stream.write(chunk)
