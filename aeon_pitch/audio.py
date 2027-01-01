"""Local capture, measurement and inference. No input device at import time."""
from dataclasses import dataclass
from functools import lru_cache
from math import log10
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from .score import Event

MAX_SECONDS = 60
FLOOR = -90


def dbfs(value):
    return max(FLOOR, 20 * log10(max(float(value), 1e-9)))


def rms_db(samples):
    import numpy as np

    return dbfs(np.sqrt(np.mean(np.square(samples), dtype=np.float64))) if samples.size else FLOOR


@dataclass(frozen=True)
class Reading:
    frames: int
    seconds: float
    rms: float
    peak: float
    bar: float
    signal: str


class Timings:
    """One worker updates phase names. Tk reads phase and measures final rendering."""
    def __init__(self, clock=perf_counter):
        self.clock = clock
        self.start = self.last = clock()
        self.phase = "Preparación"
        self.times = {}
        self.cold = None
        self.frames = None

    def advance(self, phase):
        now = self.clock()
        self.times[self.phase] = now - self.last
        self.last, self.phase = now, phase

    def elapsed(self):
        return self.clock() - self.start

    def summary(self):
        mode = {True: "Carga inicial", False: "Motor reutilizado", None: "Análisis"}[self.cold]
        stages = " · ".join(f"{k} {v:.2f}" for k, v in self.times.items())
        return f"{mode} · {stages} · Total {self.last-self.start:.2f} s"


@lru_cache(maxsize=1)
def model():
    from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
    from basic_pitch.inference import Model

    return Model(build_icassp_2022_model_path(FilenameSuffix.onnx))


def transcribe(path, *, timing=None):
    import soundfile as sf

    timing = timing or Timings()
    path = Path(path)
    if not path.is_file() or path.suffix.lower() not in (".wav", ".flac"):
        raise ValueError("Selecciona un archivo WAV o FLAC local.")
    info = sf.info(str(path))
    if not (0 < info.duration <= MAX_SECONDS and info.channels <= 2 and info.samplerate <= 96000):
        raise ValueError("Usa hasta 60 s de audio mono o estéreo, máximo 96 kHz.")

    timing.cold = not model.cache_info().currsize
    timing.advance("Motor")
    engine = model()
    from basic_pitch.inference import predict

    timing.advance("Inferencia")
    _, _, notes = predict(str(path), engine)
    timing.advance("Niveles")
    samples, rate = sf.read(str(path), dtype="float32")
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    events = [Event(float(a), float(b), int(p), float(amp),
                  rms_db(samples[round(a*rate):round(b*rate)]))
              for a, b, p, amp, _ in notes if b > a >= 0]
    timing.advance("Interfaz")
    return events


def transcribe_capture(data, rate, *, timing=None):
    import soundfile as sf

    with TemporaryDirectory(prefix="aeon-") as folder:
        path = Path(folder) / "take.wav"
        sf.write(str(path), data, rate)
        return transcribe(path, timing=timing)


class Recorder:
    def __init__(self):
        self.stream = None

    def start(self):
        if self.stream is not None:
            raise RuntimeError("Ya hay una grabación en curso.")
        import sounddevice as sd

        self.blocks = []
        self.rate = int(sd.query_devices(kind="input")["default_samplerate"])
        self.remaining = self.rate * MAX_SECONDS
        self.problem = None
        self.cursor = self.frames = 0
        self.bar = 0
        self.last_sample = perf_counter()

        def callback(data, frames, timing, status):
            if status:
                self.problem = str(status)
                raise sd.CallbackAbort
            # No Tk, logging, metering or file I/O inside PortAudio.
            block = data[:self.remaining].copy()
            self.blocks.append(block)
            self.remaining -= len(block)
            if self.remaining <= 0:
                raise sd.CallbackStop

        stream = sd.InputStream(channels=1, samplerate=self.rate, dtype="float32",
                                callback=callback)
        try:
            stream.start()
        except Exception:
            stream.close()
            raise
        self.stream = stream

    def read(self):
        """Measure each new batch exactly once, including peaks between UI updates."""
        import numpy as np

        end = len(self.blocks)
        blocks = self.blocks[self.cursor:end]
        self.cursor = end
        now = perf_counter()
        if blocks:
            data = np.concatenate(blocks)
            self.frames += len(data)
            self.last_sample = now
            rms = rms_db(data)
            peak = dbfs(np.max(np.abs(data)))
            signal = "Saturación" if peak >= -.1 else "Señal" if peak > FLOOR else "Silencio"
            self.last_level = (rms, peak, signal)
        elif not self.frames or now - self.last_sample >= .5:
            rms = peak = FLOOR
            signal = "Sin muestras"
        else:
            rms, peak, signal = self.last_level
        # Fast rise and slower decay. Keep the numerical values unsmoothed.
        target = max(0, min(72, rms + 72))
        self.bar += (.85 if target > self.bar else .35) * (target - self.bar)
        return Reading(self.frames, self.frames/self.rate, rms, peak, self.bar, signal)

    def close(self):
        if self.stream is not None:
            stream, self.stream = self.stream, None
            try:
                stream.stop()
            finally:
                stream.close()
                self.blocks = []

    def stop(self):
        import numpy as np

        blocks = self.blocks
        self.close()
        if self.problem or not blocks:
            raise ValueError(self.problem or "El micrófono no recibió audio.")
        return np.concatenate(blocks), self.rate
