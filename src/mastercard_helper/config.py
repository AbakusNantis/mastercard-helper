"""Explicit project paths and optional, local PDF configuration."""
from dataclasses import dataclass
import os
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class ImportSettings:
    python: Path
    library: Path
    model: Path
    ocr: Path

    def validate(self):
        for label, path, is_file in [('Import-Python', self.python, True),
                                     ('Nantislib-Quellordner', self.library, False),
                                     ('Qwen-Modellordner', self.model, False),
                                     ('OCR-Modell', self.ocr, True)]:
            if not (path.is_file() if is_file else path.is_dir()):
                raise ValueError(f'{label} fehlt: {path}. Bitte config.toml prüfen.')


@dataclass(frozen=True)
class Settings:
    project_dir: Path
    pdf_import: ImportSettings | None = None
    import_error: str | None = None

    @property
    def data_dir(self):
        return self.project_dir / 'data'


def load_settings(project_dir=None):
    """Resolve relative configuration paths against the explicit project root."""
    root = Path(project_dir or os.environ.get('MASTERCARD_HELPER_PROJECT_DIR') or Path.cwd()).resolve()
    path = root / 'config.toml'
    if not path.exists():
        return Settings(root, import_error='PDF-Import nicht eingerichtet. config.example.toml nach config.toml kopieren und Pfade anpassen.')
    try:
        values = tomllib.loads(path.read_text(encoding='utf-8'))['import']
        paths = {key: (root / Path(values[key])).resolve() for key in ('python', 'library', 'model', 'ocr')}
        settings = ImportSettings(**paths)
        settings.validate()
        return Settings(root, pdf_import=settings)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return Settings(root, import_error=f'PDF-Import nicht verfügbar: {exc}')
