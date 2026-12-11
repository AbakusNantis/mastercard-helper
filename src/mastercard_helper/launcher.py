"""In VSCode öffnen und mit dem Python-Play-Button starten."""
from pathlib import Path
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from .config import load_settings

def main(project_dir=None):
    root = load_settings(project_dir).project_dir
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    env = dict(os.environ, STREAMLIT_BROWSER_GATHER_USAGE_STATS='false',
               MASTERCARD_HELPER_PROJECT_DIR=str(root))
    process = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', str(Path(__file__).parent / 'ui' / 'app.py'),
                                '--server.address=127.0.0.1', f'--server.port={port}',
                                '--server.headless=true', '--browser.gatherUsageStats=false',
                                '--theme.base=light'], cwd=root, env=env)

    def open_browser():
        for _ in range(120):
            if process.poll() is not None:
                return
            try:
                with urllib.request.urlopen(url + '/_stcore/health', timeout=1) as response:
                    if response.status == 200:
                        webbrowser.open(url)
                        return
            except OSError:
                time.sleep(.5)
    threading.Thread(target=open_browser, daemon=True).start()
    try:
        process.wait()
    except KeyboardInterrupt:
        process.terminate()
        process.wait()
    return process.returncode


if __name__ == '__main__':
    sys.exit(main())
