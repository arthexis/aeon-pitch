"""Monophonic timeline. Editable events use seconds, notation uses sixteenths."""
from dataclasses import dataclass
from math import floor, isfinite

METERS = ("2/4", "3/4", "4/4", "6/8")
GRIDS = (4, 8, 16)
NAMES = "C C# D D# E F F# G G# A A# B".split()
TYPES = {16: "whole", 8: "half", 4: "quarter", 2: "eighth", 1: "16th"}


def name(pitch):
    return NAMES[pitch % 12] + str(pitch // 12 - 1)


def parse_pitch(value):
    value = value.strip().upper()
    for p in range(12, 128):
        if value in (name(p), str(p)):
            return p
    raise ValueError("Usa una nota como C4, F#4 o un número MIDI de 12 a 127.")


@dataclass(frozen=True)
class Settings:
    bpm: int = 100
    meter: str = "4/4"
    grid: int = 8

    def __post_init__(self):
        if not 30 <= self.bpm <= 240 or self.meter not in METERS or self.grid not in GRIDS:
            raise ValueError("Tempo de 30 a 240, compás o subdivisión no válidos.")

    @property
    def bar(self):
        beats, unit = map(int, self.meter.split("/"))
        return beats * 16 // unit

    @property
    def step(self):
        return 16 // self.grid

    @property
    def seconds(self):
        return 15 / self.bpm  # one sixteenth


@dataclass(frozen=True)
class Event:
    start: float
    end: float
    pitch: int
    strength: float = 1.0
    rms_db: float | None = None

    def __post_init__(self):
        if not (0 <= self.start < self.end <= 600 and 12 <= self.pitch <= 127
                and isfinite(self.strength)):
            raise ValueError("Nota inválida o fuera de los primeros 600 segundos.")


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    pitch: int | None


def above_noise(events, threshold):
    """Filter whole detections by measured audio level, never by model confidence."""
    return [event for event in events
            if threshold is None or event.rms_db is None or event.rms_db >= threshold]


def quantize(events, settings):
    """Take the loudest event at each snapped onset, cut at the next attack."""
    step = settings.step

    def snap(seconds):
        return step * floor(seconds / (settings.seconds * step) + 0.5)

    winners = {}
    for event in events:
        start = snap(event.start)
        if start not in winners or event.strength > winners[start].strength:
            winners[start] = event
    notes = []
    starts = sorted(winners)
    for i, start in enumerate(starts):
        event = winners[start]
        end = max(start + step, snap(event.end))
        if i + 1 < len(starts):
            end = min(end, starts[i + 1])
        notes.append(Span(start, end, event.pitch))
    return notes


def collision_notice(events, notes, settings):
    """Only same-grid onsets reduce the event count in quantize()."""
    hidden = len(events) - len(notes)
    if not hidden:
        return ""
    count = "1 ataque oculto" if hidden == 1 else f"{hidden} ataques ocultos"
    hint = " Prueba 1/16." if settings.grid < max(GRIDS) else ""
    return f"{count} por coincidencia de inicio en 1/{settings.grid}.{hint}"


def edit(notes, settings, index, replacement):
    """Commit the displayed grid as a new, non-overlapping editable take."""
    changed = list(notes)
    if index is not None:
        changed.pop(index)
    if replacement is not None:
        if not 0 <= replacement.start < replacement.end:
            raise ValueError("El inicio debe ser positivo o cero y la duración mayor a cero.")
        changed.append(replacement)
    changed.sort(key=lambda n: n.start)
    if any(a.end > b.start for a, b in zip(changed, changed[1:])):
        raise ValueError("Se superponen dos notas. Acorta o mueve una.")
    return [Event(n.start * settings.seconds, n.end * settings.seconds, n.pitch)
            for n in changed]


def symbols(notes, bar):
    """Yield (span, index or None, tie from previous, tie to next), including rests."""
    cursor = 0
    limit = ((notes[-1].end + bar - 1) // bar) * bar if notes else bar
    for index, note in enumerate([*notes, Span(limit, limit, None)]):
        while cursor < note.end:
            rest = cursor < note.start
            end = note.start if rest else note.end
            room = min(end - cursor, bar - cursor % bar)
            length = next(size for size in TYPES if size <= room)
            part = Span(cursor, cursor + length, None if rest else note.pitch)
            yield (part, None if rest else index, not rest and cursor > note.start,
                   not rest and part.end < note.end)
            cursor = part.end
