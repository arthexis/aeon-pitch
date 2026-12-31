import argparse
import sys
from pathlib import Path

from .audio import transcribe
from .export import write_midi, write_xml
from .score import GRIDS, METERS, Settings, collision_notice, quantize


def main(argv=None):
    parser = argparse.ArgumentParser(description="Aeon Pitch · transcripción local")
    parser.add_argument("audio", nargs="?", type=Path, help="WAV/FLAC, sin archivo abre el editor")
    parser.add_argument("--bpm", type=int, default=100)
    parser.add_argument("--meter", choices=METERS, default="4/4")
    parser.add_argument("--grid", type=int, choices=GRIDS, default=8)
    parser.add_argument("--output", type=Path, help="prefijo de los dos archivos de salida")
    args = parser.parse_args(argv)
    try:
        settings = Settings(args.bpm, args.meter, args.grid)
        if args.audio is None:
            if args.output:
                parser.error("--output requiere un archivo de audio")
            from .ui import run
            run(settings)
            return 0
        prefix = args.output or args.audio.with_suffix("")
        midi = Path(str(prefix) + ".mid")
        xml = Path(str(prefix) + ".musicxml")
        if midi.exists() or xml.exists():
            parser.error("La salida ya existe. Elige otro prefijo con --output.")
        events = transcribe(args.audio)
        notes = quantize(events, settings)
        notice = collision_notice(events, notes, settings)
        if notice:
            print(f"Aviso: {notice} Se exportan solo las notas visibles.", file=sys.stderr)
        if not notes:
            parser.error("No se detectaron notas.")
        write_midi(midi, notes, settings)
        write_xml(xml, notes, settings)
        count = "1 nota" if len(notes) == 1 else f"{len(notes)} notas"
        print(f"{count} · {midi} · {xml}")
    except Exception as exc:
        parser.exit(1, f"Aeon Pitch: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
