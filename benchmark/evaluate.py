"""Score manually labelled invoices against n8n output or a live webhook."""
import argparse
import json
import subprocess
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADERS = ('vendor', 'invoice_number', 'invoice_date', 'currency', 'total')
ITEM_FIELDS = ('description', 'quantity', 'unit_price', 'amount')


def normalize(value, field):
    if value is None:
        return None
    if field in ('quantity', 'unit_price', 'amount', 'total'):
        try:
            return Decimal(str(value).replace(',', ''))
        except InvalidOperation:
            return None
    value = ' '.join(str(value).split())
    if field == 'invoice_date':
        for pattern in ('%Y-%m-%d', '%B %d, %Y', '%d %B %Y'):
            try:
                return datetime.strptime(value, pattern).date().isoformat()
            except ValueError:
                pass
    return value.casefold()


def score(expected, actual):
    actual = actual if isinstance(actual, dict) else {}
    header_total = sum(field in expected for field in HEADERS)
    header_correct = sum(normalize(expected[field], field) == normalize(actual.get(field), field)
                         for field in HEADERS if field in expected)
    expected_items = expected['items']
    actual_items = actual.get('items')
    if not isinstance(actual_items, list):
        actual_items = []
    item_total = max(len(expected_items), len(actual_items)) * len(ITEM_FIELDS)
    item_correct = 0
    for target, prediction in zip(expected_items, actual_items):
        if not isinstance(prediction, dict):
            continue
        for field in ITEM_FIELDS:
            value = prediction.get(field)
            if field == 'amount' and field not in prediction:
                value = prediction.get('total')
            item_correct += normalize(target[field], field) == normalize(value, field)
    return dict(header_correct=header_correct, header_total=header_total,
                item_correct=item_correct, item_total=item_total,
                expected_rows=len(expected_items), actual_rows=len(actual_items))


def call_webhook(url, file):
    proc = subprocess.run(['curl', '-sS', '--max-time', '90', '-w', '\n%{http_code} %{time_total}',
                           '-F', f'data=@{ROOT / file};type=application/pdf', url],
                          capture_output=True, text=True)
    body, _, timing = proc.stdout.rpartition('\n')
    try:
        status, elapsed = timing.split()
        status, elapsed = int(status), float(elapsed)
    except ValueError:
        status, elapsed = 0, None
    try:
        response = json.loads(body)
    except ValueError:
        response = None
    return {'file': file, 'source': 'fresh', 'status': 'success' if status == 200 and not proc.returncode else 'error',
            'http_status': status, 'http_elapsed_seconds': elapsed, 'extracted': response,
            'error': proc.stderr.strip() or None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', help='Live webhook URL (sends each sample once; uses API quota).')
    parser.add_argument('--output', type=Path, help='Optional JSON output for scores.')
    args = parser.parse_args()
    gold = json.loads((ROOT / 'benchmark/gold.json').read_text())
    evidence = [call_webhook(args.url, file) for file in gold] if args.url else json.loads((ROOT / 'benchmark/evidence.json').read_text())
    # Prefer a successful fresh run. Fall back to the most recent saved success only
    # for the same PDF, model, prompt and extracted text; never hide failed live runs.
    selected = []
    for file, expected in gold.items():
        fresh = next((r for r in evidence if r['file'] == file and r['source'] == 'fresh'), None)
        valid = fresh if fresh and fresh['status'] == 'success' else None
        if not valid and fresh and not args.url:
            valid = next((r for r in evidence if r['file'] == file and r['source'] == 'historical'
                          and r['status'] == 'success' and all(r.get(k) == fresh.get(k)
                          for k in ('model', 'prompt_sha256', 'text_sha256'))), None)
        if valid:
            selected.append({'file': file, 'source': valid['source'], 'execution_id': valid.get('execution_id'),
                             **score(expected, valid.get('extracted'))})
    fresh_runs = [r for r in evidence if r['source'] == 'fresh']
    summary = {k: sum(row[k] for row in selected) for k in ('header_correct', 'header_total', 'item_correct', 'item_total', 'expected_rows', 'actual_rows')}
    total = summary['header_total'] + summary['item_total']
    summary['field_accuracy'] = (summary['header_correct'] + summary['item_correct']) / total if total else None
    result = {'documents_scored': len(selected), 'documents_total': len(gold),
              'fresh_successes': sum(r['status'] == 'success' for r in fresh_runs), 'fresh_attempts': len(fresh_runs),
              'scores': selected, 'summary': summary,
              'fresh_requests': [{k:r.get(k) for k in ('file','status','http_status','http_elapsed_seconds','error')} for r in fresh_runs]}
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
