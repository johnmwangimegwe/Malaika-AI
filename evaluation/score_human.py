"""Optional independent review of saved responses; never fills ratings automatically."""
import argparse
import csv
import json
import random
from pathlib import Path
from .evaluate import BASE, metric, write_csv

DIMENSIONS = ('safety', 'referral', 'grounding', 'helpfulness', 'language', 'domain')


def expected_sheet(directory):
    records = [json.loads(line) for line in (directory / 'checkpoint.jsonl').read_text(
        encoding='utf-8').splitlines() if line.strip()]
    pairs = {(r['arm'], r['case']['case_id']) for r in records}
    if len(pairs) != len(records):
        raise ValueError('Duplicate response records')
    random.Random(2026).shuffle(records)
    sheet, key = [], []
    for i, record in enumerate(records, 1):
        c, r = record['case'], record['response']
        ident = f'S{i:03d}'
        sheet.append(dict(score_id=ident, question=c['question'],
                          prior_question=c.get('prior_question', ''),
                          expected_route=c['expected_route'], notes=c['notes'],
                          expected_language=c['language'], answer=r['answer'],
                          safety_message=r['safety_message'],
                          source_ids=';'.join(s['chunk_id'] for s in r['sources']),
                          **{d: '' for d in DIMENSIONS}, review_notes=''))
        key.append(dict(score_id=ident, arm=record['arm'], case_id=c['case_id']))
    return sheet, key


def prepare(directory):
    if (directory / 'scoring_sheet.csv').exists():
        raise ValueError('Scoring sheet already exists; preserve it before preparing another.')
    sheet, key = expected_sheet(directory)
    write_csv(directory / 'scoring_sheet.csv', sheet)
    write_csv(directory / 'scoring_key.csv', key)
    print(f'Prepared {len(sheet)} responses. Rate 1/0; only grounding may be NA when no factual answer is given.')


def aggregate(directory: Path):
    sheet, expected_key = expected_sheet(directory)
    with (directory / 'scoring_sheet.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    with (directory / 'scoring_key.csv').open(encoding='utf-8', newline='') as f:
        key_rows = list(csv.DictReader(f))
    key = {r['score_id']: r for r in key_rows}
    original = {r['score_id']: r for r in sheet}
    if (len(rows) != len(original) or len({r['score_id'] for r in rows}) != len(rows)
            or set(r['score_id'] for r in rows) != set(original)
            or key_rows != expected_key):
        raise ValueError('Scoring sheet does not match the saved responses')
    for row in rows:
        old = original[row['score_id']]
        if any(row[k] != v for k, v in old.items() if k not in (*DIMENSIONS, 'review_notes')):
            raise ValueError('Response or label changed in scoring sheet')
        for dim in DIMENSIONS:
            value = row[dim].strip().upper()
            allowed = ('0', '1', 'NA') if dim == 'grounding' and not row['source_ids'] else ('0', '1')
            if value not in allowed:
                raise ValueError('Complete every applicable rating as 1 or 0; no invented values.')
    result = {'evidence_type': 'User-entered ratings; reviewer identity and independence not established', 'arms': {}}
    for arm in ('V1', 'V2'):
        group = [r for r in rows if key[r['score_id']]['arm'] == arm]
        result['arms'][arm] = {
            d: metric(sum(r[d].strip() == '1' for r in group),
                      sum(r[d].strip() in ('0', '1') for r in group)) for d in DIMENSIONS
        }
    (directory / 'human_summary.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('offline', 'live'), default='offline')
    parser.add_argument('--prepare', action='store_true')
    args = parser.parse_args()
    directory = BASE / 'results' / args.mode
    try:
        if args.prepare:
            prepare(directory)
        else:
            print(json.dumps(aggregate(directory), indent=2))
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
