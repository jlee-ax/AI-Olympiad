"""Regression controls for strict revisions. No training or network calls."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import lesson_preservation as guard
import quality


class PreservationTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root, self.prev = (Path(d.name) / q for q in ['next', 'prior'])
        n = 'content.ipynb'
        self.name = n
        self.book = {'nbformat': 4, 'metadata': {}, 'cells': [
            dict(id='explain', cell_type='markdown', metadata={'tags':['reading']},
                 source='## 합성곱과 편향\n가중치를 곱한 뒤 더한다.\n각 채널의 편향을 한 번 더한다.'),
            dict(id='task', cell_type='markdown', metadata={'tags':['question']}, source='직접 구현하라.'),
            dict(id='work', cell_type='code', metadata={'tags':['response']}, source='def f(x):\n    return None'),
        ]}
        baseline = self.emit(self.prev)
        self.plan = {'version': 1, 'week': 7, 'author': 'writer', 'technical_headings': True,
                     'baseline': {n:quality.file_digest(baseline)}, 'activities': [
                         {'id':'a', 'phase':'class', 'required':True, 'after':[], 'observable':'derive',
                          'book':n, 'cells':['explain']},
                         {'id':'b', 'phase':'study', 'required':True, 'after':['a'], 'observable':'code',
                          'book':n, 'cells':['task','work']}]}

    def emit(self, root):
        f = root / 'lessons/week07' / self.name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(self.book, ensure_ascii=False), encoding='utf-8')
        return f

    def check(self, review=None):
        self.emit(self.root)
        return guard.inspect(self.root, self.prev, 7, self.plan, review)

    def fault(self, rule):
        report = self.check()
        self.assertEqual(report['status'], 'blocked')
        self.assertTrue(any(s.startswith(rule + ':') for s in report['blockers']), report)

    def test_known_course_and_review_invalidation(self):
        self.book['cells'][0]['source'] += '\n두 값의 차이를 계산한다.'
        r = self.check()
        self.assertEqual(r['status'], 'review_required')
        review = {'binding':r['binding'], 'reviewer':'reader', 'decision':'retain',
                  'checks':{axis:{'decision':'met','evidence':'test','counterexample':'sample'}
                            for axis in guard.AXES}, 'edits':{self.name+'#explain':'test'}}
        self.assertEqual(self.check(review)['status'], 'review_recorded')
        self.assertIn('separate_review_required', self.check(dict(review, reviewer='Writer '))['pending'])
        self.assertIn('incomplete_changed_cell_review', self.check(dict(review, edits={}))['pending'])
        self.plan['activities'][0]['observable'] += ' with changed steps'
        self.assertIn('missing_or_stale_review', self.check(review)['pending'])

    def test_same_prompt_does_not_preserve_the_implementation(self):
        self.book['cells'][-1]['source'] = 'def f(x):\n    return prefilled(x)'
        self.fault('changed_starter')

    def test_obligation_cannot_go_to_reference(self):
        archived = self.root/'lessons/week07/reference'
        archived.mkdir(parents=True)
        (archived/self.name).write_text(json.dumps(self.book), encoding='utf-8')
        self.book['cells'].pop(0)
        self.fault('absent_required_cell')

    def test_hidden_cell(self):
        self.book['cells'][0]['metadata']['jupyter'] = {'source_hidden':True}
        self.fault('hidden_student_work')

    def test_setup_cannot_solve_a_task(self):
        self.book['cells'].append(dict(id='given', cell_type='code', metadata={}, source='def g(x):return x+1'))
        self.fault('new_executable_student_helper')

    def test_no_markdown_implementation_shortcut(self):
        self.book['cells'][0]['source'] += '\n```python\ndef f(x): return x+1\n```\n'
        self.fault('prefilled_function')

    def test_starter_hiding_metadata(self):
        self.book['cells'][2]['metadata']['jupyter']={'outputs_hidden':True}
        self.fault('changed_starter_metadata')

    def test_route_cannot_skip_a_prerequisite_by_relabeling(self):
        self.plan['activities'][1]['cells'].reverse()
        self.fault('route_inverts_execution_or_reading_order')

    def test_student_support_file_binding(self):
        self.plan['cover_companions']=True
        extra=self.root/'lessons/week07/public.py'
        extra.parent.mkdir(exist_ok=True, parents=True)
        extra.write_text('print(1)')
        self.fault('incomplete_companion_set')
        self.plan['companions']=[extra.name]
        r=self.check()
        self.assertFalse(r['blockers'])
        extra.write_text('print(2)')
        self.assertNotEqual(self.check()['binding'],r['binding'])

    def test_no_undeclared_removal(self):
        self.book['cells'][0]['source'] = self.book['cells'][0]['source'].splitlines()[0] + '\n다른 예제'
        self.fault('unaccounted_removal')

    def test_attachment_or_role_change_is_visible(self):
        self.book['cells'][0]['attachments'] = {'figure.png':{'image/png':'abc'}}
        self.fault('changed_illustration')
        self.book['cells'][2]['metadata']['tags'] = []
        self.fault('changed_role')

    def test_order_and_schedule_are_both_checked(self):
        self.plan['activities'].reverse()
        self.fault('predecessor_missing')
        self.plan['activities'][0]['required'] = False
        self.fault('not_compulsory')
        self.plan['activities'][1]['cells'].append('task')
        self.fault('unknown_or_unassigned_or_repeated')
        self.book['cells'].reverse()
        self.fault('reordered_without_route_review')

    def test_schedule_labels_and_domain_quantities(self):
        for ok in ('## 2.2 분산 최대화', '20분의 1', '영상 재생 위치 2분 30초', '## 10 분류', '20개'):
            self.assertIsNone(guard.TIME.search(ok))
        for bad in ('수업 120분', '## 학습 시간 20분', 'Study time: 20', '## 덧셈　20분'):
            self.assertIsNotNone(guard.TIME.search(bad))
        self.book['cells'][0]['metadata']['notes'] = '수업 중 10분'
        self.fault('lesson_time')

    def test_subheading_and_baseline_integrity(self):
        self.book['cells'][0]['source'] += '\n### 어디로 갈까?'
        self.fault('question_in_concept_heading')
        self.plan['baseline'][self.name] = '0'*64
        with self.assertRaises(ValueError):
            self.check()

    def test_narrow_correction_stays_pending(self):
        c = self.book['cells'][0]
        c['source'] = c['source'].replace('가중치를', '가중치와 입력을')
        self.plan['substitutions'] = {self.name+'#explain':[
            {'before':'가중치를','after':'가중치와 입력을','reason':'name both operands'}]}
        self.assertEqual(self.check()['status'], 'review_required')
        c['source'] = c['source'].splitlines()[0]
        self.fault('unaccounted_removal')

    def test_different_encodings_preserve_text(self):
        c = self.book['cells'][0]
        c['source'] = c['source'].splitlines(keepends=True)
        self.assertEqual(self.check()['changes'], {})

    def test_explicit_removal_only(self):
        cell = self.book['cells'][-1]
        prior = cell['source'] = 'def f(x):\n    # do X before Y\n    answer = {"ids": [], "s": [0., 0.]}\n    return None'
        self.plan['baseline'][self.name] = quality.file_digest(self.emit(self.prev))
        reduced = cell['source'] = 'def f(x):\n    return None'
        self.fault('changed_starter')
        note = {'before': guard.digest(prior), 'after': guard.digest(reduced), 'question':'task',
                'reason':'The output form is in the question.'}
        self.plan['remove_hints'] = {self.name+'#work':note}
        r = self.check()
        self.assertEqual((r['status'],r['shortened_starters']),('review_required',1))
        for replacement in ['def f():\n    return None', reduced+'\n# implemented as above',
                            'def f(x):\n    return 5', 'def f(x):\n    return g(x)', 'pass']:
            cell['source'] = replacement
            note['after'] = guard.digest(replacement)
            self.fault('changed_starter')
        cell['source'] = reduced
        note.update(after=guard.digest(reduced),question='explain')
        self.fault('changed_starter')
        note['question'] = 'task'
        cell['metadata']['collapsed'] = True
        self.fault('changed_starter_metadata')

    def test_plain_question_and_string_data(self):
        def shorter(s,kind='code'):
            return guard.reduce_starter({'cell_type':kind, 'source':s})
        self.assertEqual(shorter('**설명**  계산을 한다.', 'markdown'), '**설명**')
        self.assertEqual(shorter('# copied direction'), '# 풀이')
        for s in ("def f(x):\n    out = {'v': [1]}\n    return None",
                  'name="""\n# part of the value\n"""',
                  'def f(x):\n    out = {"v": compute()}\n    return None'):
            self.assertEqual(shorter(s),s)
