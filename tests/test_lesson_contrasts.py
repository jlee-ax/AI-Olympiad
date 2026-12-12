"""Synthetic controls for the supplementary contrast checker."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
import lesson_contrasts as gate


def cell(name, *tags):
    return {'id': name, 'cell_type': 'markdown', 'metadata': {'tags': list(tags)},
            'source': ['Synthetic ', name]}


class LessonContrasts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.plan = {
            'week': 1,
            'notebooks': {'a': {'path': 'a.ipynb', 'role': 'student'},
                          'b': {'path': 'b.ipynb', 'role': 'student'},
                          'key': {'path': 'key.ipynb', 'role': 'solution'}},
            'required': {'units': {'criterion': 'Distinguish raw and scaled distance.', 'mode': 'distinguish'},
                         'tie': {'criterion': 'Preserve a tie under common scaling.', 'mode': 'invariant'},
                         'why': {'criterion': 'Explain the preserved quantity.', 'mode': 'review'}}}
        self.books = {'a': [cell('principle'), cell('q', 'question')],
                      'b': [cell('q', 'question'), cell('work', 'response')],
                      'key': [cell('q', 'question'), cell('answer', 'solution')]}
        self.books['a'][0].update(cell_type='code', source='raise RuntimeError("never run")')
        row = {'student': ['a/principle', 'b/q'], 'solution': ['key/answer'], 'decision': 'pass',
               'evidence': 'The prompt asks which ordering survives a change of units.'}
        self.rows = {k: deepcopy(row) for k in self.plan['required']}
        self.rows['units']['cases'] = [{'id': 'raw', 'sound': 0, 'wrong': 0},
                                       {'id': 'scaled', 'sound': 1, 'wrong': 0}]
        self.rows['tie']['cases'] = [{'id': 'equal', 'sound': [1, 1], 'wrong': [1.0, 1]}]
        self.record = {'author': 'Writer', 'reviewer': 'Reader', 'reviews': self.rows}
        self.freeze()

    def write(self, name, value):
        data = json.dumps(value).encode()
        (self.root / name).write_bytes(data)
        return sha256(data).hexdigest()

    def freeze(self):
        self.record['requirements_sha256'] = self.write('required.json', self.plan)
        self.record['sha256'] = {name: self.write(name + '.ipynb', {'nbformat': 4, 'cells': cells})
                                 for name, cells in self.books.items()}
        self.write('review.json', self.record)

    def inspect(self):
        self.write('review.json', self.record)
        return gate.inspect(self.root, 'required.json', 'review.json')

    def cli(self, code, status):
        files = lambda: {p.name: p.read_bytes() for p in self.root.iterdir()}
        before = files()
        proc = subprocess.run([sys.executable, '-B', str(TOOLS / 'lesson_contrasts.py'),
                               '--root', str(self.root), '--requirements', 'required.json',
                               '--review', 'review.json'], capture_output=True, text=True)
        self.assertEqual(before, files())
        self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
        result = json.loads(proc.stdout)
        self.assertEqual((result['authority'], result['status']), ('advisory_only', status))
        return result

    def test_read_only_and_raw_snapshot_binding(self):
        result = self.cli(0, 'consistent_recorded_evidence')
        self.assertEqual(result['findings']['units']['different_cases'], ['scaled'])
        self.assertEqual(result['findings']['tie']['different_cases'], [])
        for path in ['required.json', 'a.ipynb', 'b.ipynb', 'key.ipynb']:
            with (self.root / path).open('ab') as f:
                f.write(b'\n')
        self.assertEqual(len(self.cli(1, 'blocked')['blockers']), 4)
        (self.root / 'review.json').unlink()
        self.cli(2, 'invalid')

    def test_wrong_method_survives_all_cases_or_breaks_intended_tie(self):
        self.rows['units']['cases'][1]['wrong'] = 1.0
        self.rows['tie']['cases'][0]['wrong'] = [0, 1]
        blocked = self.inspect()['blockers']
        self.assertIn('units: wrong method matches every supplied case', blocked)
        self.assertIn('tie: expected equal outcomes', blocked)

    def test_coverage_and_recorded_independence(self):
        del self.record['sha256']['b']
        self.record['reviewer'] = '  WRITER  '
        self.rows['unexpected'] = self.rows.pop('why')
        self.rows['units']['decision'] = 'revise'
        self.rows['tie']['decision'] = 'uncertain'
        self.assertCountEqual(self.inspect()['blockers'], [
            'same_author_and_reviewer', 'b: missing, extra or stale notebook digest',
            'unexpected: unexpected review', 'why: missing review', 'units: revise', 'tie: uncertain'])

    def test_bad_roles_missing_ids_or_missing_actual_prompt_and_solution(self):
        self.rows['why']['student'].append('key/q')
        self.assertIn('why: unknown or wrong-role student cell key/q', self.inspect()['blockers'])
        for role, ref in [('student', 'b/work'), ('student', 'key/q'), ('student', 'a/missing'),
                          ('solution', 'key/q'), ('solution', 'a/q'), ('solution', 'key/missing')]:
            with self.subTest(ref=ref):
                self.rows['why'][role] = [ref]
                self.assertEqual(self.inspect()['status'], 'blocked')
                self.rows['why'][role] = self.rows['units'][role]

    def test_untagged_books_and_other_weeks(self):
        for cells in self.books.values():
            for item in cells:
                item['metadata'] = {}
        self.plan['week'] = 10
        self.freeze()
        self.assertEqual(self.inspect()['blockers'], [])

    def test_incomplete_or_malformed_evidence(self):
        row = self.rows['units']
        cases = row['cases']
        for key, value in [('student', []), ('solution', ['key/answer'] * 2), ('decision', True),
                           ('evidence', '  '), ('evidence', {}), ('cases', []), ('cases', [cases[0]] * 2),
                           ('cases', [{'id': 'x', 'sound': 1}])]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.rows['units'] = {**row, key: value}
                self.inspect()
        self.rows['units'] = row
        for bad in [None, '', [], {}, True, '0', [0], float('nan'), float('inf')]:
            with self.subTest(outcome=bad), self.assertRaises(ValueError):
                cases[0]['wrong'] = bad
                self.inspect()

    def test_frozen_requirements_and_modes_are_mandatory(self):
        for obj, key, bad in [(self.plan, 'week', True), (self.plan, 'week', 11),
                              (self.plan, 'required', {}), (self.plan['notebooks']['a'], 'role', 'other'),
                              (self.plan['required']['units'], 'criterion', ' '),
                              (self.plan['required']['units'], 'mode', 'review'),
                              (self.plan['required']['units'], 'mode', 'unknown')]:
            original, obj[key] = obj[key], bad
            self.freeze()
            with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                self.inspect()
            obj[key] = original

    def test_case_labels_and_close_numeric_decisions(self):
        self.rows['units']['cases'] = [{'id': 'direction', 'sound': 'up', 'wrong': 'down'},
                                       {'id': 'choice', 'sound': True, 'wrong': True}]
        self.assertEqual(self.inspect()['findings']['units']['different_cases'], ['direction'])
        path = self.root / 'review.json'
        raw = path.read_bytes()
        path.write_bytes(raw.replace(b'1.0', b'1.00000000000000000001'))
        self.assertIn('tie: expected equal outcomes', self.cli(1, 'blocked')['blockers'])
        path.write_bytes(raw.replace(b'1.0', b'1e400'))
        self.cli(2, 'invalid')

    def test_invalid_notebook_and_root_escape(self):
        for item in [cell('q'), cell('new', 'solution'), dict(cell('blank'), source='  ')]:
            self.books['a'].append(item)
            self.freeze()
            with self.assertRaises(ValueError):
                self.inspect()
            self.books['a'].pop()
        (self.root / 'outside').symlink_to(Path(__file__).resolve())
        with self.assertRaisesRegex(ValueError, 'outside root'):
            gate.inspect(self.root, 'outside', 'review.json')
        self.plan['notebooks']['key']['path'] = 'a.ipynb'
        self.freeze()
        with self.assertRaisesRegex(ValueError, 'Duplicate notebook'):
            self.inspect()

    def test_duplicate_json_keys_at_every_input_boundary(self):
        for name in ('required.json', 'review.json', 'b.ipynb'):
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(b'{"nested": {"x": 1, "x": 2}}')
            self.assertIn('Duplicate JSON key', self.cli(2, 'invalid')['errors'][0])
            path.write_bytes(original)


if __name__ == '__main__':
    unittest.main()
