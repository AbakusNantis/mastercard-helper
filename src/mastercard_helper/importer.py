from pathlib import Path
import os
import subprocess
import tempfile
import threading
import hashlib


class ImportJob:
    """One sequential import job per app process. UI reruns do not interrupt it."""
    def __init__(self):
        self.messages = []
        self.running = False
        self.guard = threading.Lock()

    def log(self, message):
        with self.guard:
            self.messages.append(message)

    def snapshot(self):
        with self.guard:
            return self.running, '\n'.join(self.messages)

    def start(self, service, settings, *, input_dirs=None):
        with self.guard:
            if self.running:
                return
            self.running = True
            self.messages = []
        threading.Thread(target=self.run, args=(service, settings), kwargs={'input_dirs': input_dirs}, daemon=True).start()

    def find_pdfs(self, input_dirs):
        files = set()
        def on_error(error):
            self.log(f'FEHLER – Quellordner nicht lesbar: {error}')
        for directory in input_dirs:
            try:
                root = Path(directory).resolve()
                if not root.is_dir():
                    self.log(f'FEHLER – Quellordner fehlt: {root}')
                    continue
            except OSError as exc:
                on_error(exc)
                continue
            for folder, dirs, names in os.walk(root, followlinks=False, onerror=on_error):
                accessible = []
                for name in dirs:
                    try:
                        if not Path(folder, name).is_symlink() and not Path(folder, name).is_junction():
                            accessible.append(name)
                    except OSError as exc:
                        on_error(exc)
                dirs[:] = accessible
                for name in names:
                    try:
                        path = Path(folder, name)
                        if path.suffix.lower() == '.pdf' and path.is_file():
                            files.add(path.resolve())
                    except OSError as exc:
                        on_error(exc)
        return sorted(files, key=lambda path: str(path).casefold())

    def run(self, service, settings, *, input_dirs=None):
        with self.guard:
            self.running = True
        try:
            settings.validate()
            files = self.find_pdfs((service.inbox,) if input_dirs is None else input_dirs)
            if not files:
                self.log('Keine PDFs in den Eingangsordnern gefunden.')
            for pdf in files:
                try:
                    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
                    if digest in service.known_digests():
                        self.log(f'{pdf}: bereits importiert, übersprungen.')
                        continue
                    self.log(f'{pdf}: Import läuft …')
                    with tempfile.TemporaryDirectory(dir=service.data_dir) as work:
                        # Process a private snapshot so a changed inbox file cannot invalidate its hash.
                        snapshot = Path(work) / pdf.name
                        snapshot.write_bytes(pdf.read_bytes())
                        digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
                        target = Path(work) / 'result.xlsx'
                        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8',
                                   HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                                   PYTHONPATH=str(settings.library))
                        with subprocess.Popen([str(settings.python), '-u', str(Path(__file__).with_name('import_worker.py')),
                                               str(snapshot), str(target), '--model', str(settings.model),
                                               '--ocr', str(settings.ocr)], cwd=work, env=env,
                                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                              text=True, encoding='utf-8', errors='replace') as process:
                            for line in process.stdout:
                                self.log(line.rstrip())
                            if process.wait() != 0:
                                raise ValueError('PDF-Erkennung fehlgeschlagen. Details siehe Protokoll; Modellpfad und CUDA prüfen.')
                        added = service.register_import(pdf, target, digest)
                        self.log(f'{pdf.name}: ' + ('erfolgreich aufgenommen.' if added else 'bereits vorhanden.'))
                except Exception as exc:
                    self.log(f'{pdf.name}: FEHLER – {exc}')
        except Exception as exc:
            self.log(f'FEHLER – {exc}')
        finally:
            with self.guard:
                self.running = False
