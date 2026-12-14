from pathlib import Path

import pytest

from mastercard_helper.config import load_settings
from mastercard_helper.importer import ImportJob


def test_relative_paths_survive_missing_gpu_config(tmp_path):
    (tmp_path / 'config.toml').write_text("[paths]\nmastercard='Karten 2026'\nkontoauszuege='Auszüge'\ndatev_export='DATEV'\n", encoding='utf-8')
    settings = load_settings(tmp_path)
    assert settings.pdf_import is None and settings.paths_error is None
    assert settings.paths.mastercard == tmp_path / 'Karten 2026'
    assert settings.paths.kontoauszuege == tmp_path / 'Auszüge'
    assert not settings.paths.datev_export.exists()


def test_absolute_paths_and_legacy(tmp_path):
    assert load_settings(tmp_path).paths is None
    folder = str(tmp_path / 'Absolute source')
    (tmp_path / 'config.toml').write_text(f"[paths]\nmastercard='{folder}'\nkontoauszuege='{folder}'\ndatev_export='{folder}'\n", encoding='utf-8')
    assert load_settings(tmp_path).paths.input_dirs == (Path(folder), Path(folder))


@pytest.mark.parametrize('entries', ["mastercard=''", "mastercard=42", "mastercard='somewhere'"])
def test_explicit_bad_section_never_falls_back(tmp_path, entries):
    (tmp_path / 'config.toml').write_text('[paths]\n' + entries, encoding='utf-8')
    settings = load_settings(tmp_path)
    assert settings.paths is None and settings.paths_error


def test_recursive_overlapping_sources_and_missing_folder(tmp_path):
    card, bank, datev = [tmp_path / name for name in ('card', 'bank', 'datev')]
    (card / '2026').mkdir(parents=True)
    bank.mkdir()
    datev.mkdir()
    for path in (card / 'root.pdf', card / '2026' / 'nested.PDF', bank / 'bank.pdf', datev / 'not-an-input.pdf'):
        path.write_bytes(b'pdf')
    (card / 'ignore.txt').touch()
    job = ImportJob()
    files = job.find_pdfs([tmp_path / 'missing', card, card / '2026', bank])
    assert len(files) == 3 and not any(p.is_relative_to(datev) for p in files)
    assert 'Quellordner fehlt' in job.snapshot()[1]


def test_unreadable_source_does_not_stop_others(tmp_path, monkeypatch):
    from mastercard_helper import importer
    blocked, available = tmp_path / 'blocked', tmp_path / 'available'
    blocked.mkdir()
    available.mkdir()
    (available / 'good.pdf').touch()
    walk = importer.os.walk
    def unreadable(root, **kwargs):
        if root == blocked:
            kwargs['onerror'](PermissionError('blocked'))
            return iter(())
        return walk(root, **kwargs)
    monkeypatch.setattr(importer.os, 'walk', unreadable)
    job = ImportJob()
    assert job.find_pdfs([blocked, available]) == [available / 'good.pdf']
    assert 'nicht lesbar' in job.snapshot()[1]
