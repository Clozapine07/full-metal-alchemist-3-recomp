r"""Compare tagged diagnostic logs without copying their contents into reports.

Usage: python trace_summary.py baseline.err candidate.err --metric "frames=frame=(?P<value>\d+)"
Metrics count matching lines; an optional named `value` capture collects integer statistics.
"""
import argparse
import codecs
import json
import operator
import re
from collections import Counter
from pathlib import Path

TAG = re.compile(r"^\s*\[([^\]\r\n]{1,100})\]")


def encoding_for(path):
    with path.open('rb') as stream:
        prefix = stream.read(4)
    if prefix.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return 'utf-32'
    if prefix.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return 'utf-16'
    return 'utf-8-sig'


def integer(text):
    return int(text, 0) if text.lower().lstrip('+-').startswith('0x') else int(text, 10)


def summarize(path, metrics):
    path = Path(path)
    tags = Counter()
    records = {name: dict(count=0, first_line=None, last_line=None, invalid_values=0,
                         first=None, last=None, min=None, max=None) for name in metrics}
    lines = 0
    with path.open(encoding=encoding_for(path), errors='replace') as stream:
        for lines, line in enumerate(stream, 1):
            tag = TAG.match(line)
            if tag:
                tags[tag.group(1)] += 1
            for name, regex in metrics.items():
                match = regex.search(line)
                if not match:
                    continue
                record = records[name]
                record['count'] += 1
                if record['first_line'] is None:
                    record['first_line'] = lines
                record['last_line'] = lines
                if 'value' not in regex.groupindex:
                    continue
                try:
                    value = integer(match.group('value'))
                except (ValueError, TypeError, AttributeError):
                    record['invalid_values'] += 1
                    continue
                if record['first'] is None:
                    record.update(first=value, min=value, max=value)
                record['last'] = value
                record['min'] = min(record['min'], value)
                record['max'] = max(record['max'], value)
    return dict(path=str(path), lines=lines, tags=dict(sorted(tags.items())), metrics=records)


def compare(baseline, candidate):
    return {name: dict(baseline=baseline.get(name, 0), candidate=candidate.get(name, 0),
                       delta=candidate.get(name, 0)-baseline.get(name, 0))
            for name in sorted(baseline.keys() | candidate.keys())}


def parse_metrics(items):
    metrics = {}
    for definition in items:
        name, sep, pattern = definition.partition('=')
        if not sep or not name or not pattern or name in metrics:
            raise ValueError(f'Invalid or duplicate metric: {definition!r}; expected NAME=REGEX')
        metrics[name] = re.compile(pattern)
    return metrics


EXPECTATION = re.compile(r'^(.+)\.(count|first_line|last_line|invalid_values|first|last|min|max)(>=|<=|==|!=|>|<)([+-]?\d+)$')
OPS = {'>=': operator.ge, '<=': operator.le, '==': operator.eq,
       '!=': operator.ne, '>': operator.gt, '<': operator.lt}


def check_logging_budgets(data, budgets):
    checks = {}
    for item in budgets:
        name, sep, count = item.partition('=')
        if not sep or name not in data['metrics'] or name in checks:
            raise ValueError(f'Invalid or duplicate logging budget {item!r}; expected metric=positive_integer')
        limit = int(count)
        if limit <= 0:
            raise ValueError(f'Logging budget must be positive: {item!r}')
        observed = data['metrics'][name]['count']
        checks[name] = dict(limit=limit, observed=observed, reached=observed >= limit)
    return checks


def evaluate_expectations(data, rules, budgets=None):
    budgets = budgets or {}
    results = []
    for rule in rules:
        match = EXPECTATION.fullmatch(rule)
        if not match:
            raise ValueError(f'Invalid expectation {rule!r}; expected metric.field>=integer')
        name, field, op, limit = match.groups()
        if name not in data['metrics']:
            raise ValueError(f'Unknown metric in expectation: {name!r}')
        actual = data['metrics'][name][field]
        expected = int(limit)
        if budgets.get(name, {}).get('reached', False):
            results.append(dict(rule=rule, actual=actual, expected=expected, passed=None, status='inconclusive_logging_budget'))
        else:
            passed = actual is not None and OPS[op](actual, expected)
            results.append(dict(rule=rule, actual=actual, expected=expected, passed=passed, status='pass' if passed else 'fail'))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path, nargs='?')
    parser.add_argument('--metric', action='append', default=[], metavar='NAME=REGEX')
    parser.add_argument('--cap', action='append', default=[], metavar='METRIC=N', help='Known logging budget: reaching it makes the result inconclusive (exit 3), not a runtime failure')
    parser.add_argument('--expect', action='append', default=[], metavar='METRIC.FIELD>=N', help='Check candidate (or only log) and exit 1 on failure')
    parser.add_argument('--json', action='store_true', help='Machine-readable report')
    args = parser.parse_args()
    try:
        metrics = parse_metrics(args.metric)
        base = summarize(args.baseline, metrics)
        candidate = summarize(args.candidate, metrics) if args.candidate else None
        selected = candidate if candidate is not None else base
        budgets = check_logging_budgets(selected, args.cap)
        checks = evaluate_expectations(selected, args.expect, budgets)
    except (OSError, ValueError, re.error) as exc:
        parser.error(str(exc))
    inconclusive = any(budget['reached'] for budget in budgets.values())
    exit_code = 3 if inconclusive else (0 if all(check['passed'] for check in checks) else 1)
    report = {'baseline': base, 'expectations': checks, 'logging_budgets': budgets, 'inconclusive': inconclusive}
    if candidate is not None:
        report.update(candidate=candidate, tag_comparison=compare(base['tags'], candidate['tags']))
    if args.json:
        print(json.dumps(report, indent=2))
        return exit_code
    for data in (base, candidate):
        if data is None:
            continue
        print(f"{data['path']}: {data['lines']} lines, {len(data['tags'])} distinct tags")
        for name, stats in data['metrics'].items():
            print(f"  {name}: {stats['count']} matches; lines {stats['first_line']}..{stats['last_line']}; "
                  f"first={stats['first']} last={stats['last']} min={stats['min']} max={stats['max']} "
                  f"invalid_values={stats['invalid_values']}")
    if candidate:
        print('Tag counts (baseline -> candidate, delta):')
        for name, stats in report['tag_comparison'].items():
            print(f"  {name}: {stats['baseline']} -> {stats['candidate']} ({stats['delta']:+d})")
    else:
        for name, count in base['tags'].items():
            print(f'  {name}: {count}')


    for name, budget in budgets.items():
        print(f"Logging budget {name}: {budget['observed']}/{budget['limit']} records" + (' (INCONCLUSIVE: budget reached)' if budget['reached'] else ''))
    for check in checks:
        print('{}: {} (actual={})'.format(check['status'].upper(), check['rule'], check['actual']))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())


