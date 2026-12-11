"""Run in the existing Nantislib GPU environment, separate from the UI."""
import argparse
import sys


def main():
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('target')
    parser.add_argument('--model', required=True)
    parser.add_argument('--ocr', required=True)
    args = parser.parse_args()
    from nantislib.statement_reader import StatementReader
    with StatementReader(model_path=args.model, ocr_rec_model_path=args.ocr) as reader:
        result = reader.read(args.source)
        if not result.complete:
            raise ValueError('Nicht alle PDF-Seiten wurden verarbeitet. Import abgebrochen.')
        result.to_excel(args.target)
        print(f'Erkannt: {len(result.rows)} Buchungen. Prüfhinweise bitte in der Oberfläche kontrollieren.', flush=True)


if __name__ == '__main__':
    main()
