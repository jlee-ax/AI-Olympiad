"""Read real banks. Exercise prior failure mechanisms on disposable copies."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from review_bank import inspect_bank


class ReviewBankTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def copy(self, week=4):
        self.week = week
        folder = Path(f'lessons/week{week:02}/review')
        self.path = self.root / folder
        shutil.copytree(ROOT / folder, self.path, dirs_exist_ok=True)
        self.manifest = json.loads((self.path / 'review_manifest.json').read_bytes())
        self.items = self.manifest['items']

    def result(self):
        (self.path / 'review_manifest.json').write_text(json.dumps(self.manifest), encoding='utf-8')
        return inspect_bank(self.root, self.week)

    def blocked(self, *messages):
        result = self.result()
        self.assertEqual(result['status'], 'blocked', result)
        for message in messages:
            self.assertIn(message, '\n'.join(result['blockers']))

    def edit(self, ref, teacher=False, **changes):
        """Refresh file digests so a failure must identify more than stale bytes."""
        name = f"week{self.week:02}_review{'_teacher' if teacher else ''}.ipynb"
        path = self.path / name
        book = json.loads(path.read_bytes())
        cell = next(c for c in book['cells'] if c['id'] == ref)
        cell.update(changes)
        path.write_text(json.dumps(book), encoding='utf-8')
        role = 'teacher' if teacher else 'student'
        files = self.manifest['files']
        file = files[name if name in files else role]
        file['sha256'] = sha256(path.read_bytes()).hexdigest()
        file['bytes' if name in files else 'size_bytes'] = path.stat().st_size
        receipts = self.manifest['validation'].get('notebooks', {})
        if 'sha256' in receipts:
            receipts['sha256'][name] = file['sha256']
        elif role + '_sha256' in receipts:
            receipts[role + '_sha256'] = file['sha256']

    def test_real_banks_only_read(self):
        for week in (1, 2, 3, 4):
            with self.subTest(week=week):
                result = inspect_bank(ROOT, week)
                self.assertEqual(result['status'], 'consistent', result)
                self.assertEqual(result['counts']['selected'], 3 if week == 1 else 5)
                self.assertEqual(result['counts']['items'], 15)

    def test_missing_and_malformed_inputs(self):
        self.assertEqual(inspect_bank(self.root, 6)['status'], 'invalid')
        self.copy()
        (self.path / 'week04_review.ipynb').write_text('{"cells":[],"cells":[]}', encoding='utf-8')
        self.assertEqual(self.result()['status'], 'invalid')

    def test_unrelated_week_and_one_item(self):
        # Reuse an existing decision in a different week without prescribing a 5/5/5 split.
        self.copy()
        self.week = 7
        old, self.path = self.path, self.root / 'lessons/week07/review'
        self.path.mkdir(parents=True)
        item = json.loads(json.dumps(self.items[0]).replace('w4-', 'w7-'))
        bank = dict(status='passed_local', fresh_solver_and_retry=True, no_unresolved_item_defects=True,
                    execution=dict(status='passed', matched_prompts=1, matched_signatures=0, blank_stubs=0))
        self.manifest = dict(schema_version=2, items=[item], question_count=1, kind_counts={'selected': 1},
                             coverage={'boundary': {'items': [1]}}, files={}, validation={'bank': bank},
                             sources=self.manifest['sources'], technical_references=self.manifest['technical_references'])
        for suffix in ('', '_teacher'):
            name = f'week07_review{suffix}.ipynb'
            book = json.loads((old / name.replace('week07', 'week04')).read_bytes())
            book['cells'] = [c for c in book['cells'] if '-01-' in c['id']]
            for cell in book['cells']:
                cell['id'] = cell['id'].replace('w4-', 'w7-')
            raw = json.dumps(book).encode()
            (self.path / name).write_bytes(raw)
            self.manifest['files'][name] = dict(path=f'lessons/week07/review/{name}', bytes=len(raw),
                sha256=sha256(raw).hexdigest(), cells=len(book['cells']), code_cells=0, contains_answers=bool(suffix))
        result = self.result()
        self.assertEqual(result['status'], 'consistent', result)
        self.assertEqual(result['counts'], dict(items=1, selected=1, written=0, code=0))

    def test_recorded_week4_controls(self):
        # A valid locator from another item escaped the former contrast check.
        self.copy()
        item = self.items[8]
        item['feedback_link'] = item['scoring']['locator'] = self.items[7]['feedback_link']
        self.blocked('Item 9: wrong feedback locator')
        self.items[6]['feedback_review'] = ''
        self.blocked('Item 7: feedback review')
        for case in self.items[11]['counterexamples']:
            case['wrong'] = case['sound']
        self.blocked('Item 12: shortcut matches every case')
        self.items[13]['invariance']['transformed'][-1] += 1
        self.blocked('Item 14: invariance mismatch')
        self.manifest['files']['week04_review.ipynb']['sha256'] = '0' * 64
        self.blocked('student: stale notebook digest')

    def test_rich_evidence_cannot_fall_back_to_legacy(self):
        self.copy()
        del self.items[0]['cells']
        self.items[1]['changed_case']['id'] = 3
        self.items[2]['sources'].append('unknown')
        self.items[3]['answer_check']['matched'] = False
        self.items[4]['single_answer_index'] = 2
        self.items[5]['teacher_source_sha256']['w4-06-key'] = '0' * 64
        self.items[6]['answer_check']['retry_matched'] = False
        self.items[7]['answer_check']['contrast_criteria'] = ['decision8', 'feedback9']
        self.items[10]['execution']['matched'] -= 1
        self.items[11]['execution']['cell_source_sha256'] = '0' * 64
        self.items[12]['cells']['feedback'] = 'w4-14-feedback'
        self.items[13]['signature'] = self.items[14]['signature']
        self.manifest['validation']['bank']['execution']['matched_prompts'] -= 1
        self.blocked("Item 1: 'cells'", 'Item 2: retry', 'Item 3: unknown source', 'Item 4: first-pass',
                     'Item 5: choice', 'Item 6: teacher cell digest', 'Item 7: retry',
                     'Item 8: wrong review criteria', 'Item 11: execution',
                     'Item 12: stale execution', 'Item 13: wrong answer', 'Item 14: stale signature',
                     'inconsistent execution records')

    def test_student_leaks_and_misalignment_despite_fresh_file_digests(self):
        self.copy()
        self.edit('w4-01-work', metadata={'tags': ['solution']})
        changed = '## 02. Changed\nDifferent content'
        self.edit('w4-02-prompt', teacher=True, source=changed)
        self.items[1]['teacher_source_sha256']['w4-02-prompt'] = sha256(changed.encode()).hexdigest()
        self.edit('w4-03-prompt', source='## 04. Changed\nWrong number')
        self.edit('w4-11-function', source='def disagree(L, R, a, b, c, d): return []')
        self.edit('w4-12-function', source='def fragile(rows, x, other): pass')
        self.edit('w4-13-run', teacher=True, source='retire(labels13, votes13)')
        self.edit('w4-14-data', teacher=True, source='rows14 = []')
        self.edit('w4-15-run', outputs=[{'output_type': 'stream', 'text': 'saved'}])
        teacher = json.loads((self.path / 'week04_review_teacher.ipynb').read_bytes())
        key = next(c for c in teacher['cells'] if c['id'] == 'w4-07-key')
        self.edit('w4-05-work', source=key['source'])
        self.blocked('teacher material', 'teacher content', 'prompt mismatch', 'prompt heading',
                     'nonblank student stub', 'signature mismatch', 'argument mismatch', 'shared data',
                     'saved student output')

    def test_legacy_bindings_and_coverage(self):
        self.copy(1)
        self.edit('w1-01-answer', teacher=True, source='## 01. Another title\nExplanation')
        self.manifest['validation']['cases'][0]['pass'] = False
        self.blocked('teacher heading mismatch', 'kernel case mismatch')
        self.copy(2)
        self.items[0]['n'] = 2
        self.manifest['kind_counts']['written'] -= 1
        self.items[10]['function_check'] = self.items[11]['function_check']
        self.blocked('Item numbers', 'kind counts', 'Area coverage', 'wrong function check')
        self.copy(3)
        self.items[0]['student_source_sha256'] = '0' * 64
        self.items[1]['answer_check']['student_prompt_sha256'] = '0' * 64
        self.items[10]['executable_evidence']['teacher_function_sha256'] = '0' * 64
        self.manifest['validation']['functions']['failed_current_cases'] = 1
        self.blocked('student cell digest', 'stale answer check', 'stale function evidence', 'Unresolved review')


if __name__ == '__main__':
    unittest.main()
