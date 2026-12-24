import tempfile
import unittest
from pathlib import Path
from trace_summary import compare, parse_metrics, summarize, evaluate_expectations, check_logging_budgets


class TraceSummaryTests(unittest.TestCase):
    def test_counts_values_and_encodings(self):
        with tempfile.TemporaryDirectory() as folder:
            first = Path(folder) / 'first.log'
            second = Path(folder) / 'second.log'
            first.write_text('[tick] frame=007\n[wait] frame=0x10\n[tick] frame=bad\nuntagged\n', encoding='utf-8-sig')
            second.write_text('[tick] frame=21\n[new] frame=-2\n', encoding='utf-16')
            metrics = parse_metrics([r'frame=frame=(?P<value>\S+)', r'wait=^\[wait\]'])
            a, b = summarize(first, metrics), summarize(second, metrics)
            self.assertEqual(a['lines'], 4)
            self.assertEqual(a['tags'], {'tick': 2, 'wait': 1})
            self.assertEqual(a['metrics']['frame'], dict(count=3, first_line=1, last_line=3, invalid_values=1, first=7, last=16, min=7, max=16))
            self.assertEqual(b['metrics']['frame']['min'], -2)
            self.assertEqual(b['metrics']['wait']['count'], 0)
            self.assertEqual(compare(a['tags'], b['tags']), {'new': {'baseline': 0, 'candidate': 1, 'delta': 1}, 'tick': {'baseline': 2, 'candidate': 1, 'delta': -1}, 'wait': {'baseline': 1, 'candidate': 0, 'delta': -1}})

    def test_duplicate_and_invalid_metrics(self):
        for entries in (['missing'], ['x=a', 'x=b'], ['=a']):
            with self.assertRaises(ValueError):
                parse_metrics(entries)

    def test_expectations(self):
        data = {'metrics': {'frames': {'count': 3, 'max': 127, 'min': None}}}
        checks = evaluate_expectations(data, ['frames.count>=3', 'frames.max>127', 'frames.min!=5'])
        self.assertEqual([c['passed'] for c in checks], [True, False, False])
        with self.assertRaises(ValueError):
            evaluate_expectations(data, ['absent.count==0'])
        with self.assertRaises(ValueError):
            evaluate_expectations(data, ['frames.unknown==0'])

    def test_logging_budget(self):
        data = {'metrics': {'frames': {'count': 128, 'max': 127}}}
        budget = check_logging_budgets(data, ['frames=128'])
        self.assertTrue(budget['frames']['reached'])
        checks = evaluate_expectations(data, ['frames.max>=128'], budget)
        self.assertIsNone(checks[0]['passed'])
        self.assertEqual(checks[0]['status'], 'inconclusive_logging_budget')
        self.assertFalse(check_logging_budgets(data, ['frames=200'])['frames']['reached'])
        for invalid in (['frames=0'], ['unknown=10'], ['frames=128', 'frames=200']):
            with self.assertRaises(ValueError):
                check_logging_budgets(data, invalid)

    def test_empty_log(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'empty.log'
            path.touch()
            result = summarize(path, parse_metrics(['x=x']))
            self.assertEqual(result['lines'], 0)
            self.assertEqual(result['metrics']['x']['count'], 0)


if __name__ == '__main__':
    unittest.main()


