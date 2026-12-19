"""Regression and transfer controls for one-run evidence reuse and score traces."""
from pathlib import Path
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import quality
from test_quality import normal_bundle, check


class RecheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in (quality.CATALOG, quality.CONTRACT, 'curriculum/student-plan.html',
                     quality.UNIT_SPECIFICATIONS, quality.THEORY_SPECIFICATION):
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, path)
        self.bundle = normal_bundle(self.root)

    def test_one_inspection_per_current_review_reopens_after_edit(self):
        with patch.object(quality, 'review_freshness', wraps=quality.review_freshness) as fresh, \
                patch.object(quality, '_parse_html', wraps=quality._parse_html) as html, \
                patch.object(quality, 'regions', wraps=quality.regions) as index:
            report = quality.evaluate(self.bundle, self.root)
        self.assertTrue(report['ready_for_review'])
        self.assertEqual(fresh.call_count, len(report['selective_review']['active_review_ids']))
        self.assertEqual(index.call_count, 1)
        self.assertEqual(html.call_count, 1)
        receipt = self.root / 'fixture-receipt.json'
        receipt.write_bytes(receipt.read_bytes().replace(b'true', b'null'))
        again = quality.evaluate(self.bundle, self.root)
        self.assertFalse(again['ready_for_review'])
        self.assertTrue(again['selective_review']['stale_review_ids'])

    def test_same_length_mid_run_edit_cannot_reuse_a_pin(self):
        path = self.root / 'execution-only.json'
        shutil.copyfile(self.root / 'fixture-receipt.json', path)
        execution = self.bundle['units'][0]['execution']
        execution['evidence'] = [dict(execution['evidence'][0], path=path.name)]
        stamp = path.stat()
        verify = quality._EvaluationFiles.verify

        def changed(index):
            path.write_bytes(path.read_bytes().replace(b'true', b'null'))
            os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
            verify(index)
        with patch.object(quality._EvaluationFiles, 'verify', changed):
            with self.assertRaisesRegex(ValueError, 'changed during evaluation'):
                quality.evaluate(self.bundle, self.root)

    def test_required_fit_is_per_stage_not_always_the_entire_training_set(self):
        ab = ['a1', 'a2', 'b1', 'b2']
        abgh = ab + ['g1', 'g2', 'h1', 'h2']
        spec = dict(kind='split_fit', train=abgh, validation=['c1', 'd1'], test=['t'], fit_ids=ab, test_used_for_selection=False)
        self.assertTrue(quality.oracle(spec)['fit_train_only'])
        spec['required_fit_ids'] = abgh
        self.assertFalse(quality.oracle(spec)['fit_matches_required'])
        # Even declaring a leaked or stale result as expected must not pass K07.
        self.bundle['claims'][0]['oracle'] = dict(spec, expected=quality.oracle(spec))
        self.assertEqual(check(quality.evaluate(self.bundle, self.root), 'K07')['status'], 'failed')
        for ids in (ab, abgh):
            self.assertTrue(quality.oracle(dict(spec, required_fit_ids=ids, fit_ids=ids[::-1]))['fit_matches_required'])
        self.assertFalse(quality.oracle(dict(spec, fit_ids=abgh + ['a1']))['fit_matches_required'])
        for bad in (dict(required_fit_ids=['c1']), dict(train=abgh + ['a1']),
                    dict(test_used_for_selection=None), dict(validation=[True])):
            with self.assertRaises(ValueError):
                quality.oracle(dict(spec, **bad))


class TraceTests(unittest.TestCase):
    def trace(self, scores):
        rows = [dict(id=key, label=y, score=x) for key, y, x in
                zip(['P6', 'P7', 'Q6', 'Q7'], [1, -1, 1, -1], scores, strict=True)]
        return quality.oracle(dict(kind='binary_score_trace', rows=rows, thresholds=[2, 5/4, -1/8, -1]))

    def test_same_auc_different_decision(self):
        correct = self.trace([5/4, 2, -1/8, 5/4])
        altered = self.trace([0, 5/4, -1/8, 0])
        self.assertEqual((correct['auc'], altered['auc']), (1/8, 1/8))
        self.assertEqual(correct['decisions'][1]['positive_ids'], ['P6', 'P7', 'Q7'])
        self.assertEqual(correct['decisions'][1]['f1'], 2/5)
        self.assertEqual(altered['decisions'][1]['f1'], 0)
        self.assertEqual(correct['decisions'][2]['positive_ids'], correct['decisions'][3]['positive_ids'])

    def test_absent_class_and_ambiguous_inputs(self):
        rows = [dict(id='test', label=-1, score=1)]
        trace = quality.binary_score_trace(rows, [2])
        self.assertIsNone(trace['auc'])
        self.assertIsNone(trace['decisions'][0]['f1'])
        for candidate, cuts in [(rows * 2, [1]), (rows, [1, 1]), (rows, [True]),
                                ([dict(rows[0], label=True)], [1]), (rows, [float('inf')])]:
            with self.assertRaises(ValueError):
                quality.binary_score_trace(candidate, cuts)


if __name__ == '__main__':
    unittest.main()
