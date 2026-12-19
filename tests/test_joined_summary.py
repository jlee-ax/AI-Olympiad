"""Operators can request a small view without bypassing a single joined check."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import review_preflight as joined
import test_review_preflight as fixture


class JoinTests(unittest.TestCase):
    def setUp(self):
        self.test = fixture.ReviewPreflightTest()
        self.test.setUp()
        self.addCleanup(self.test.doCleanups)

    def test_same_file_does_not_mean_same_exercise(self):
        t = self.test
        file = t.root / 'two.ipynb'
        file.write_text(json.dumps({'nbformat': 4, 'metadata': {}, 'cells': [
            {'id': cid, 'metadata': {}, 'source': cid, 'cell_type': 'markdown'} for cid in ('alpha', 'beta')]}))
        sha = hashlib.sha256(file.read_bytes()).hexdigest()
        t.depth['target'].update(artifact=file.name, artifact_sha256=sha)
        t.depth['comparisons'][0]['student_task_locators'] = ['cell:alpha']
        source = t.paths['paths'][0]['provenance']['independent_assessment']
        source.update(path=file.name, sha256=sha)
        for anchor, mismatched in [('beta', True), ('alpha', False), ('cell:alpha', False)]:
            source.update(locator=anchor)
            result = t.run_check()
            codes = [r['code'] for r in result['blockers']]
            self.assertEqual('comparison_task_mismatch' in codes, mismatched)
            self.assertIn('review_context_not_bound', codes)

        source.update(locator='cell:absent')
        self.assertIn('comparison_task_missing', [item['code'] for item in t.run_check()['blockers']])
        source.update(locator='cell:alpha')
        t.depth['comparisons'][0]['student_task_locators'] = ['cell:absent']
        self.assertIn('comparison_task_missing', [item['code'] for item in t.run_check()['blockers']])

    def test_summary_preserves_reason_and_exact_failed_source(self):
        t = self.test
        self.assertEqual(joined.summary(t.run_check())['status'], 'consistent_recorded_context')
        path = t.add_local_source('extra', 'input.txt')
        t.refresh_state()
        path.write_text('Edited since review')
        full = t.run_check()
        before = deepcopy(full)
        result = joined.summary(full)
        self.assertEqual(before, full)
        self.assertEqual(full['blockers'], result['blockers'])
        self.assertEqual('input.txt', result['failed_bindings'][0]['path'])
        self.assertEqual(result['workflow']['reason'], full['workflow']['reason'])
        self.assertEqual(result['status'], 'blocked')

    def test_equal_session_replayed_once_and_different_session_blocks(self):
        t = self.test
        supplied = {'events': ['first']}
        evaluated = {'scope': {'lesson_path': 'lesson.txt'}, 'ready_for_review': True, 'synthetic': True,
                     'comparisons': [], 'session_sha256': joined.discovery_loop.digest(supplied),
                     'revision': joined.discovery_loop.VERSION, 'status': 'recorded_ready'}
        report = {'status': 'passed', 'ready_for_review': True, 'discovery': evaluated}
        def run(value):
            return joined.preflight(t.root, t.depth, t.graph, t.paths, t.state, {}, t.semantic_review, value)
        with patch('quality.evaluate', return_value=report), \
             patch.object(joined.discovery_loop, 'inspect', return_value=evaluated) as replay:
            run(supplied)
            replay.assert_not_called()
            separated = run({'events': ['second']})
            self.assertIn('discovery_session_mismatch', [b['code'] for b in separated['blockers']])
            self.assertEqual(replay.call_count, 1)


if __name__ == '__main__':
    unittest.main()
