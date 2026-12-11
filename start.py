"""VSCode Play entry point; all application code lives in src/mastercard_helper."""
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parent
    python = root / '.venv' / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    if not python.is_file():
        raise SystemExit('Bitte zuerst im Projektordner ausführen: poetry install')
    process = subprocess.Popen([str(python), '-m', 'mastercard_helper'], cwd=root)
    try:
        return process.wait()
    except KeyboardInterrupt:
        # The console signal is also delivered to the package launcher, which stops its server.
        try:
            return process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.terminate()
            return process.wait()


if __name__ == '__main__':
    raise SystemExit(main())
