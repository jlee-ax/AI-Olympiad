"""Synthetic, unnumbered controls for mirrored notebook sections."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_graph_paths import codes, fixture, semantic_fixture
from test_lesson_contrasts import cell
import graph_paths
import lesson_contrasts


class FeedbackBinding(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        # Opaque, different IDs, different source storage, reversed teacher order.
        self.student = [cell('oak', 'question'), cell('data'), cell('ash', 'question')]
        self.teacher = [
            dict(cell('east', 'question'), source='Synthetic ash'),
            cell('lime', 'solution'), cell('mint', 'solution'),
            dict(cell('west', 'question'), source='Synthetic oak'),
            cell('teal', 'solution'), cell('working'), cell('blue', 'solution')]
        self.rows = {
            'reason': {'student': ['s/oak', 's/data'], 'solution': ['t/teal']},
            'repair': {'student': ['s/oak'], 'solution': ['t/teal', 't/blue']},
            'joint': {'student': ['s/oak', 's/ash'], 'solution': ['t/mint', 't/teal']}}

    def write(self, name, data):
        raw = json.dumps(data).encode()
        (self.root / name).write_bytes(raw)
        return sha256(raw).hexdigest()

    def contrast(self):
        plan = {'week': 1, 'notebooks': {'s': {'path': 's.ipynb', 'role': 'student'},
                                        't': {'path': 't.ipynb', 'role': 'solution'}},
                'required': {k: {'criterion': 'Fixture', 'mode': 'review'} for k in self.rows}}
        hashes = {k: self.write(k + '.ipynb', {'nbformat': 4, 'cells': cells})
                  for k, cells in [('s', self.student), ('t', self.teacher)]}
        reviews = {k: dict(row, evidence='Synthetic', decision='pass') for k, row in self.rows.items()}
        self.write('record', {'author': 'A', 'reviewer': 'B', 'sha256': hashes, 'reviews': reviews,
                              'requirements_sha256': self.write('plan', plan)})
        return lesson_contrasts.inspect(self.root, 'plan', 'record')['blockers']

    def test_shared_selective_and_reordered_contrasts(self):
        self.assertEqual(self.contrast(), [])
        self.rows['repair']['solution'].reverse()
        self.rows['joint']['student'].reverse()
        self.assertEqual(self.contrast(), [])
        self.rows['repair']['solution'] = ['t/blue']
        self.assertEqual(self.contrast(), [])

    def test_foreign_item_even_with_one_correct_cell_and_current_hashes(self):
        for refs in [['t/teal', 't/mint'], ['t/mint'], ['t/lime', 't/mint']]:
            with self.subTest(refs=refs):
                self.rows['repair']['solution'] = refs
                self.assertTrue(any('repair: t/mint' in b for b in self.contrast()))
        self.rows['repair'].update(student=['s/ash'], solution=['t/teal'])
        self.assertIn('repair: t/teal', self.contrast()[0])

    def route(self):
        graph, spec = fixture(self.root)
        digest = self.write('book.ipynb', {'nbformat': 4, 'cells': self.student + self.teacher})
        provenance = spec['paths'][0]['provenance']
        for role, name in [('independent_assessment', 'oak'), ('feedback', 'blue')]:
            provenance[role].update(path='book.ipynb', sha256=digest, locator=name)
        review = semantic_fixture(graph, spec)
        row = review['comparisons'][0]
        row['independent_assessment']['evidence'][0]['locator'] = 'cell:oak'
        row['problem_specific_key']['evidence'][0]['locator'] = 'teal'
        return graph, spec, review

    def test_swapped_feedback_rebound_in_both_records(self):
        graph, spec, review = self.route()
        spec['paths'][0]['provenance']['feedback']['locator'] = 'mint'
        review['path_spec_sha256'] = graph_paths.canonical_sha256(spec)
        review['comparisons'][0]['feedback']['evidence'][0]['locator'] = 'mint'
        mechanical, content = graph_paths.inspect_reviews(graph, spec, review, self.root)
        self.assertEqual(mechanical['status'], 'declared_path_complete')
        self.assertEqual(content['status'], 'gap')
        self.assertEqual(codes(content), {'mismatched_feedback'})
        self.assertIn('mint', content['findings'][0]['message'])

    def test_repeated_disjoint_and_mixed_evidence(self):
        for dimension, locators, code in [
            ('feedback', ['blue', 'cell:blue'], 'duplicate_item_binding'),
            ('feedback', ['teal'], 'missing_item_binding'),
            ('independent_assessment', ['data'], 'missing_item_binding'),
            ('independent_assessment', ['oak', 'ash'], 'mismatched_item_binding'),
            ('problem_specific_key', ['oak'], 'mismatched_item_binding'),
            ('problem_specific_key', ['teal', 'lime'], 'mismatched_item_binding')]:
            with self.subTest(dimension=dimension, locators=locators):
                graph, spec, review = self.route()
                item = review['comparisons'][0][dimension]
                item['evidence'] = [dict(item['evidence'][0], locator=name) for name in locators]
                result = graph_paths.inspect_semantic_review(graph, spec, review, self.root)
                self.assertIn(code, codes(result))

    def test_current_snapshot_once_per_call_and_no_persistent_cache(self):
        graph, spec, review = self.route()
        refs = review['comparisons'][0]['independent_assessment']['evidence']
        refs.insert(0, dict(refs[0], locator='data'))
        before = deepcopy((graph, spec, review))
        read = Path.read_bytes
        with patch.object(Path, 'read_bytes', autospec=True, side_effect=read) as reads:
            mechanical, content = graph_paths.inspect_reviews(graph, spec, review, self.root)
        self.assertCountEqual([call.args[0].name for call in reads.call_args_list], ['book.ipynb', 'lesson.txt'])
        self.assertEqual(content['status'], 'recorded_design_met')
        self.assertEqual(before, (graph, spec, review))
        self.assertEqual(mechanical, graph_paths.inspect_paths(graph, spec, self.root))
        path = self.root / 'book.ipynb'
        path.write_bytes(path.read_bytes() + b'\n')
        self.assertEqual(graph_paths.inspect_semantic_review(graph, spec, review, self.root)['status'], 'stale')

    def test_malformed_explicit_tags_cannot_silently_disable_the_check(self):
        for bad in ['question', ['question', 'solution'], ['question', 'question']]:
            with self.subTest(tags=bad):
                self.teacher[0]['metadata']['tags'] = bad
                result = graph_paths.inspect_semantic_review(*self.route(), self.root)
                self.assertEqual(result['status'], 'invalid')
                self.assertIn('invalid_notebook', codes(result))


if __name__ == '__main__':
    unittest.main()
