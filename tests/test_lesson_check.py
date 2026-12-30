"""Private rehearsal is opt-in. Ordinary checks read material and name follow-up work."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import lesson
import lesson_probes
import quality


class WeeklyCheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(ROOT / 'curriculum', self.root / 'curriculum')
        shutil.copytree(ROOT / 'lessons', self.root / 'lessons')

    def mutate(self, name, cid, edit):
        path = self.root / 'lessons/week04' / name
        nb = quality.load(path)
        cell = next(c for c in nb['cells'] if c['id'] == cid)
        edit(cell)
        path.write_text(json.dumps(nb, ensure_ascii=False), encoding='utf-8')

    def test_all_decisions_available_without_manuscripts_or_dependencies(self):
        for week in range(1, 11):
            brief = lesson.brief(self.root, week)
            self.assertTrue(all(brief[k] for k in ('decision', 'minimum', 'ceiling', 'transfer', 'sources')))
            self.assertTrue(brief['assessment'] and brief['interface'])
            self.assertTrue(all(locator.startswith('http') for locator in brief['sources'].values()))
        brief = lesson.brief(self.root, 4)
        self.assertIn('최종 선택 후 한 번', brief['assessment'])
        self.assertEqual(brief['student_plan'], 'curriculum/student-plan.html#week-4')
        for week, scope in [(True, 'lesson'), (4, 'wrong')]:
            with self.assertRaises(ValueError):
                lesson.inspect_week(self.root, week, scope)
        script = ROOT / 'tools/lesson.py'
        response = subprocess.run([sys.executable, '-B', '-S', str(script), '--root', str(self.root),
                                   '--week', '6', '--plan'], text=True, capture_output=True)
        self.assertEqual(response.returncode, 0)
        self.assertEqual(json.loads(response.stdout)['status'], 'plan_only')

    def test_lesson_and_bank_distinct_and_zero_execution(self):
        with patch('subprocess.run', side_effect=AssertionError('Unexpected execution')):
            report = lesson.inspect_week(self.root, 4, against=ROOT)
        self.assertEqual(report['status'], 'consistent')
        self.assertEqual(report['lesson']['tagged_questions'], 15)
        self.assertEqual(report['review']['counts']['items'], 15)
        self.assertEqual(report['execution']['status'], 'not_run')
        self.assertEqual(report['review_changes'], {})
        self.assertEqual(report['lesson']['probes'][0]['trace']['direction_changed'], [34, 34, 51])

    def test_published_support_walk_and_affected_items_only(self):
        for week in range(1, 5):
            report = lesson.inspect_week(self.root, week)
            self.assertEqual(report['review']['support']['status'], 'linked', report['blockers'])
            self.assertEqual(report['status'], 'blocked' if week == 2 else 'consistent', report['blockers'])
        file = self.root / 'lessons/week03/week03_regression.ipynb'
        nb = quality.load(file)
        next(c for c in nb['cells'] if c['id'] == 'linear')['source'] = 'Changed support'
        file.write_text(json.dumps(nb))
        report = lesson.inspect_week(self.root, 3)
        self.assertEqual(report['status'], 'review_required')
        changed = report['review']['support']['affected_items']
        self.assertEqual(list(changed), ['R:linear'])
        self.assertIn(1, changed['R:linear'])
        self.assertLess(len(changed['R:linear']), 15)

    def test_broken_and_conditional_comparison_targets(self):
        file = self.root / 'lessons/week04/review/review_manifest.json'
        doc = quality.load(file)
        doc['items'][1]['explanation'] = 'teacher/explain02'
        doc['items'][2]['closest_tasks']['within_bank'] = 3
        doc['items'][3]['closest_tasks']['core'] = 1
        doc['items'][4]['closest_tasks']['prior'] = 'w3-99-prompt'
        doc['existing_task_crosswalk'][11]['anchors'][0] = 'study/missing'
        file.write_text(json.dumps(doc))
        report = lesson.inspect_week(self.root, 4)
        self.assertEqual(report['status'], 'blocked')
        for message in ('Item 2 explanation', 'Item 3:', 'Item 4:', 'Item 5:', 'Existing task 12'):
            self.assertIn(message, str(report['blockers']))

    def test_prior_bank_drift_has_local_impact(self):
        file = self.root / 'lessons/week03/review/week03_review.ipynb'
        file.write_bytes(file.read_bytes() + b'\n')
        report = lesson.inspect_week(self.root, 4)
        self.assertEqual(report['status'], 'review_required')
        changed = report['review']['support']['affected_items']
        self.assertIn(3, changed[str(file.relative_to(self.root))])
        self.assertNotIn(1, changed[str(file.relative_to(self.root))])

    def test_solver_sees_changed_reasoning_even_if_ids_are_unchanged(self):
        self.mutate('week04_teacher.ipynb', 'feedback14', lambda c: c.update(source=['Changed feedback.']))
        report = lesson.inspect_week(self.root, 4, 'lesson', against=ROOT)
        self.assertEqual(report['status'], 'review_required')
        self.assertEqual(report['review_changes']['lessons/week04/week04_teacher.ipynb']['cells'], ['feedback14'])
        self.assertEqual(lesson.inspect_week(self.root, 4, 'review', against=ROOT)['status'], 'consistent')

    def test_reused_response_or_mismatched_question(self):
        self.mutate('week04_classification.ipynb', 'work01', lambda c: c.update(execution_count=2))
        self.mutate('week04_teacher.ipynb', 'task02', lambda c: c.update(source=['Other conditions.']))
        with patch('subprocess.run', side_effect=AssertionError('Should block before execution')):
            report = lesson.inspect_week(self.root, 4, run_trusted=True)
        self.assertEqual(report['status'], 'blocked')
        self.assertIn('work01', str(report['blockers']))
        self.assertIn('question text differs', str(report['blockers']))

    def test_fresh_permutation_passes_but_wrong_tie_answer_fails(self):
        def changed(cell):
            text = ''.join(cell['source'])
            cell['source'] = text.replace('[8,8,51]', '[34,8,51]')
        self.mutate('week04_teacher.ipynb', 'explain14', changed)
        report = lesson.inspect_week(self.root, 4, 'lesson')
        self.assertEqual(report['status'], 'blocked')
        self.assertIn('work14', str(report['blockers']))

    def test_no_phantom_completion_for_a_missing_week_or_pair(self):
        # Keep the negative fixture independent of which weeks now have lessons.
        week = self.root / 'lessons/week07'
        if week.is_dir():
            week.rename(self.root / 'held_out_week07')
        self.assertFalse(week.exists())
        result = lesson.inspect_week(self.root, 7, 'lesson')
        self.assertEqual(result['status'], 'blocked')
        (self.root / 'lessons/week04/review/week04_review_teacher.ipynb').unlink()
        self.assertEqual(lesson.inspect_week(self.root, 4, 'review')['status'], 'blocked')

    def test_week_two_equal_final_answer_requires_matching_evidence(self):
        folder = ROOT / 'lessons/week02'
        cells = quality.load(folder / 'week02_temporal_preprocessing.ipynb')['cells']
        student = {c['id']: ''.join(c['source']) for c in cells}
        key = (folder / 'week02_temporal_preprocessing_teacher.md').read_text(encoding='utf-8')
        old = 'positives score 0 and −1/8, and the negatives 5/4 and 0.'
        good = 'positives score 5/4 and −1/8, and the negatives 2 and 5/4.'
        issue = lesson_probes.temporal_trace(student, key.replace(good, old))
        fixed = lesson_probes.temporal_trace(student, key.replace(old, good))
        self.assertEqual(issue['trace'], fixed['trace'])
        self.assertEqual(len(issue['errors']), 2)
        self.assertEqual(fixed['errors'], [])
        correct = key.replace(old, good).replace('= 1/8.', '= 0.125.')
        self.assertFalse(lesson_probes.temporal_trace(student, correct)['errors'])
        student['ae6c7104'] = student['ae6c7104'].replace('| 17 | bronze', '| 25 | bronze')
        changed = lesson_probes.temporal_trace(student, correct)
        self.assertTrue(any('student table' in error for error in changed['errors']))

    def test_prompt_swap_blank_feedback_and_lost_tie(self):
        file = 'week04_teacher.ipynb'
        book = quality.load(self.root / 'lessons/week04' / file)
        old = {c['id']: c['source'] for c in book['cells']}
        for target, source in [('task01', 'task02'), ('task02', 'task01')]:
            self.mutate(file, target, lambda c: c.update(source=old[source]))
        self.mutate(file, 'feedback14', lambda c: c.update(source=[' ']))
        self.mutate('week04_model_selection.ipynb', 'work14', lambda c:
                    c.update(source=''.join(c['source']).replace('[34,"B",[1,3]]', '[34,"B",[1,4]]')))
        result = lesson.inspect_week(self.root, 4, 'lesson')
        for where in ('task01', 'task02', 'feedback14', 'first tied row', 'different inputs'):
            self.assertIn(where, str(result['blockers']))


if __name__ == '__main__':
    unittest.main()

    def test_ordinary_status_separates_work_from_inspection(self):
        r = lesson.inspect_week(self.root, 4, 'lesson')
        self.assertTrue(r['lesson']['revision_signals']['coding_responses'])
        self.assertEqual(r['implementation']['status'], 'not_checked')
        self.assertGreaterEqual(len(r['brief']['evidence_to_collect']), 4)
        name = 'week04_classification.ipynb'
        nb = quality.load(self.root / 'lessons/week04' / name)
        cell = next(c for c in nb['cells'] if c['cell_type']=='markdown' and 'question' not in c['metadata'].get('tags', []))
        def add_signal(c):
            c['source'] = ''.join(c['source']) + '\n## 무슨 일이 생길까?\n학습 시간 12분\n'
        self.mutate(name, cell['id'], add_signal)
        r = lesson.inspect_week(self.root, 4, 'lesson', against=ROOT)
        signals = r['lesson']['revision_signals']
        self.assertTrue(any(s.endswith('#' + cell['id']) for s in signals['time_labels']))
        self.assertTrue(any(s.endswith('#' + cell['id']) for s in signals['concept_headings_to_read']))
        self.assertEqual(r['status'], 'review_required')
