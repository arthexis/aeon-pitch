"""Prepare the local Python 3.12 environment and start the desktop app."""
import hashlib
import importlib.metadata as metadata
from pathlib import Path
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv"
PINS = ROOT / "requirements-win.txt"
MARKER = ENV / ".aeon-ready"
URL = ("https://files.pythonhosted.org/packages/d3/68/384dcaa2493497581ef7a0f18c76ce35afa26ea8a8d703f4761bdae632e6/"
       "basic_pitch-0.4.0.tar.gz")
SHA = "6f48ac4b909c990fd59460622137a03b857c829bb1f3e65c71708da576ab68e5"


def onnx_source(folder):
    """Build from the authenticated upstream source, adapting only project metadata."""
    archive = folder / "source.tar.gz"
    with urlopen(URL, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("La descarga de Basic Pitch no coincide con la version esperada.")
    archive.write_bytes(data)
    with tarfile.open(archive) as tar:
        sources = [member for member in tar if "/tests/" not in member.name]
        tar.extractall(folder, members=sources, filter="data")
    project = folder / "basic_pitch-0.4.0"
    config = project / "pyproject.toml"
    text = config.read_text(encoding="utf8")
    changes = {
        'version = "0.4.0"': 'version = "0.4.0+aeon.onnx.1"',
        "onnxruntime; platform_system == 'Windows' and python_version < '3.11'": "onnxruntime",
        "tensorflow>=2.4.1,<2.15.1; platform_system != 'Darwin' and python_version >= '3.11'":
            "tensorflow>=2.4.1,<2.15.1; platform_system != 'Darwin' and python_version == '3.11'",
    }
    for old, new in changes.items():
        if text.count(old) != 1:
            raise ValueError("Metadatos de Basic Pitch inesperados.")
        text = text.replace(old, new)
    config.write_text("# Aeon Pitch: ONNX runtime for Python 3.12.\n" + text, encoding="utf8")
    return project


def fingerprint():
    digest = hashlib.sha256()
    files = [ROOT / "pyproject.toml", PINS, Path(__file__)]
    files.extend(sorted((ROOT / "aeon_pitch").glob("*.py")))
    for path in files:
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def current(key):
    if not MARKER.is_file() or MARKER.read_bytes() != key.encode():
        return False
    try:
        app = metadata.distribution("aeon-pitch")
        for source in (ROOT / "aeon_pitch").glob("*.py"):
            installed = app.locate_file("aeon_pitch/" + source.name)
            if not installed.is_file() or installed.read_bytes() != source.read_bytes():
                return False
        for line in PINS.read_text(encoding="utf8").splitlines():
            if line.strip() and not line.startswith("#"):
                name, version = line.strip().split("==")
                if metadata.version(name) != version:
                    return False
    except metadata.PackageNotFoundError:
        return False
    return True


def pip(*args):
    return subprocess.run([sys.executable, "-I", "-m", "pip", *args], cwd=ROOT).returncode


def prepare():
    if (sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12)
            or sysconfig.get_platform() != "win-amd64"
            or Path(sys.prefix).resolve() != ENV.resolve() or sys.prefix == sys.base_prefix):
        raise RuntimeError("Se necesita una .venv local de CPython 3.12 x64.")
    try:
        import tkinter  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("Falta Tcl/Tk en CPython 3.12 x64.") from exc

    key = fingerprint()
    if current(key) and pip("check") == 0:
        print("Aeon Pitch - Entorno reutilizado.", flush=True)
        return

    MARKER.unlink(missing_ok=True)
    print("Aeon Pitch - Preparando dependencias locales. Puede tardar varios minutos.", flush=True)
    with tempfile.TemporaryDirectory(prefix="aeon-build-") as tmp:
        engine = onnx_source(Path(tmp))
        if pip("install", "-c", str(PINS), str(engine), ".") or pip("check"):
            raise RuntimeError("Error de dependencias. Revisa la conexion y los mensajes de pip.")
    MARKER.write_bytes(key.encode())
    print("Aeon Pitch - Entorno preparado.", flush=True)


def main():
    try:
        prepare()
        if sys.argv[1:] == ["--check"]:
            from aeon_pitch import ui  # noqa: F401
            return 0
        return subprocess.call([sys.executable, "-I", "-m", "aeon_pitch"], cwd=ROOT)
    except Exception as exc:
        print(f"Aeon Pitch - Fallo al preparar el entorno local: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
