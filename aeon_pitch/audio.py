"""Local-only capture and inference. Device imports are deferred until Record."""
from pathlib import Path
from tempfile import TemporaryDirectory

from .score import Event

MAX_SECONDS = 60


def transcribe(path):
    import soundfile as sf

    path = Path(path)
    if not path.is_file() or path.suffix.lower() not in (".wav", ".flac"):
        raise ValueError("Selecciona un archivo WAV o FLAC local.")
    info = sf.info(str(path))
    if not (0 < info.duration <= MAX_SECONDS and info.channels <= 2 and info.samplerate <= 96000):
        raise ValueError("Usa hasta 60 s de audio mono o estéreo, máximo 96 kHz.")

    from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
    from basic_pitch.inference import predict

    model = build_icassp_2022_model_path(FilenameSuffix.onnx)
    _, _, notes = predict(str(path), model)
    return [Event(float(a), float(b), int(p), float(amp)) for a, b, p, amp, _ in notes
            if b > a >= 0]


def transcribe_capture(data, rate):
    import soundfile as sf

    with TemporaryDirectory(prefix="aeon-") as folder:
        path = Path(folder) / "take.wav"
        sf.write(str(path), data, rate)
        return transcribe(path)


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

        def callback(data, frames, timing, status):
            if status:
                self.problem = str(status)
                raise sd.CallbackAbort
            self.blocks.append(data[:self.remaining].copy())
            self.remaining -= frames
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
