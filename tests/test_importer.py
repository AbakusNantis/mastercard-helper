from mastercard_helper.importer import ImportJob
from mastercard_helper import ReceiptService


def test_worker_failure_continues_and_creates_no_list(tmp_path, monkeypatch, import_settings):
    store = ReceiptService(tmp_path / 'data')
    (store.inbox / 'broken.pdf').write_bytes(b'broken')
    (store.inbox / 'next.PDF').write_bytes(b'next')
    seen = []
    class FailedProcess:
        stdout = ['Modell konnte nicht geladen werden\n']
        def __init__(self, args, **kwargs):
            seen.append(args)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def wait(self):
            return 1
    monkeypatch.setattr('mastercard_helper.importer.subprocess.Popen', FailedProcess)
    job = ImportJob()
    job.running = True
    job.run(store, import_settings)
    assert len(seen) == 2
    assert not store.list_statements()
    assert not job.running
    assert 'FEHLER' in job.snapshot()[1]


def test_empty_inbox_finishes(tmp_path, import_settings):
    store = ReceiptService(tmp_path / 'data')
    job = ImportJob()
    job.running = True
    job.run(store, import_settings)
    assert not job.running
    assert 'Keine PDFs' in job.snapshot()[1]


def test_successful_worker_registers_and_identical_pdf_is_skipped(tmp_path, monkeypatch, import_settings):
    from pathlib import Path
    from shutil import copyfile
    from conftest import seed_statement
    service = ReceiptService(tmp_path / 'data')
    seed_statement(ReceiptService(tmp_path / 'seed-data'), tmp_path)
    card, bank = tmp_path / 'card', tmp_path / 'bank'
    (card / '2026').mkdir(parents=True)
    bank.mkdir()
    (card / '2026' / 'fixture.pdf').write_bytes(b'original input')
    (bank / 'same-content.PDF').write_bytes(b'original input')
    calls = []

    class SuccessfulWorker:
        stdout = ['one page processed\n']

        def __init__(self, args, **kwargs):
            calls.append(args)
            assert Path(args[3]).read_bytes() == b'original input'
            assert kwargs['env']['PYTHONPATH'] == str(import_settings.library)
            assert '--model' in args and '--ocr' in args
            copyfile(tmp_path / 'fixture.xlsx', args[4])

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def wait(self):
            return 0

    monkeypatch.setattr('mastercard_helper.importer.subprocess.Popen', SuccessfulWorker)
    job = service.import_pdfs(import_settings, input_dirs=[card, bank])
    assert 'FEHLER' not in job.snapshot()[1]
    assert len(service.list_statements()) == 1
    rows, _ = service.read_statement(service.list_statements()[0]['ID'])
    assert rows[0]['Status'] == 'offen'
    repeated = service.import_pdfs(import_settings, input_dirs=[card, bank])
    assert 'übersprungen' in repeated.snapshot()[1]
    assert len(calls) == 1


def test_real_worker_process_with_synthetic_nantislib(service, tmp_path):
    """Exercise the worker CLI and process environment without GPU dependencies."""
    from pathlib import Path
    import sys
    from conftest import seed_statement
    from mastercard_helper.config import ImportSettings
    seed_statement(ReceiptService(tmp_path / 'seed-data'), tmp_path)
    library = tmp_path / 'library'
    package = library / 'nantislib'
    package.mkdir(parents=True)
    (package / '__init__.py').write_text('', encoding='utf-8')
    module = '''
from pathlib import Path
from shutil import copyfile
from types import SimpleNamespace
class StatementReader:
    def __init__(self, **kwargs):
        pass
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def read(self, source):
        assert Path(source).read_bytes() == b'test PDF snapshot'
        return SimpleNamespace(complete=True, rows=[1], to_excel=lambda target: copyfile(
            Path(__file__).parents[2] / 'fixture.xlsx', target))
'''
    (package / 'statement_reader.py').write_text(module, encoding='utf-8')
    ocr = tmp_path / 'ocr.onnx'
    ocr.touch()
    settings = ImportSettings(Path(sys.executable), library, tmp_path, ocr)
    (service.inbox / 'input.pdf').write_bytes(b'test PDF snapshot')
    job = service.import_pdfs(settings)
    assert 'FEHLER' not in job.snapshot()[1], job.snapshot()[1]
    assert len(service.list_statements()) == 1
