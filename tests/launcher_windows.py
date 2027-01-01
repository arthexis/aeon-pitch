"""Run the real double-click path from a different working directory on Windows."""
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
assert " " in str(root)
marker = root / ".venv" / ".aeon-ready"
pins = root / "requirements-win.txt"


def launch(ok=True, offline=False):
    env = os.environ.copy()
    if offline:
        env["PIP_NO_INDEX"] = "1"
    result = subprocess.run(
        ["cmd.exe", "/d", "/c", "call", str(root / "AeonPitch.bat"), "--check"],
        cwd=root.parent, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        timeout=550,
    )
    sys.stdout.buffer.write(result.stdout)
    assert (result.returncode == 0) == ok
    return result.stdout


assert not marker.exists()
original = pins.read_bytes()
try:
    pins.write_bytes(original + b"\nnumpy==0.0.0\n")
    assert b"Error de dependencias" in launch(ok=False, offline=True)
    assert not marker.exists()
finally:
    pins.write_bytes(original)
assert b"Entorno preparado" in launch()
stamp = marker.stat().st_mtime_ns
assert b"Entorno reutilizado" in launch(offline=True)
assert marker.stat().st_mtime_ns == stamp

# A change must invalidate the old marker even if preparation subsequently fails.
try:
    pins.write_bytes(original + b"\nnumpy==0.0.0\n")
    assert b"Error de dependencias" in launch(ok=False, offline=True)
    assert not marker.exists()
finally:
    pins.write_bytes(original)
assert b"Entorno preparado" in launch()
