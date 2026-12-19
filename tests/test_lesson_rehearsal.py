"""Trusted replay uses disposable inputs and reports no notebook outputs."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import lesson_rehearsal as replay

kernel = unittest.skipUnless(all(importlib.util.find_spec(m) for m in ('ipykernel', 'nbformat')),
                             'Install ipykernel and nbformat for trusted notebook tests')


class RehearsalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.note('one.ipynb', 'x = 2')

    def note(self, name, *source):
        cells = [dict(id=f'cell-{i}', cell_type='code', metadata={}, source=s, outputs=[],
                      execution_count=None) for i, s in enumerate(source)]
        raw = json.dumps(dict(nbformat=4, nbformat_minor=5, metadata={}, cells=cells)).encode()
        (self.root / name).write_bytes(raw)
        return raw

    def test_only_explicit_regular_notebooks_before_any_execution(self):
        (self.root / 'link.ipynb').symlink_to('one.ipynb')
        (self.root / 'dir.ipynb').mkdir()
        self.note('one.txt', 'pass')
        self.note('empty.ipynb')
        duplicate = self.note('bad.ipynb', 'pass', 'pass').replace(b'cell-1', b'cell-0')
        (self.root / 'bad.ipynb').write_bytes(duplicate)
        with patch.object(replay, '_worker') as worker:
            for names in ([], ['one.ipynb', 'missing.ipynb'], ['one.ipynb'] * 2, ['one.txt'],
                          ['one.ipynb', './one.ipynb'], ['bad.ipynb'],
                          ['empty.ipynb'], ['link.ipynb'], ['dir.ipynb'], ['dir.ipynb/../one.ipynb'],
                          [str(self.root / 'one.ipynb')]):
                with self.subTest(names=names):
                    self.assertEqual(replay.rehearse(self.root, names)['status'], 'blocked')
            worker.assert_not_called()

    def test_missing_runtime_never_selects_another_profile(self):
        with patch.dict(sys.modules, {'nbformat': None}):
            count, status, reason = replay._execute(b'')
        self.assertEqual((count, status), (0, 'unavailable'))
        self.assertIn('nbformat', reason)

    def test_detects_earlier_input_change_at_end_of_batch(self):
        self.note('two.ipynb', 'pass')
        original = self.root / 'one.ipynb'
        before = original.read_bytes()

        def worker(raw):
            if raw != before:
                original.write_bytes(before + b' ')
            return 0, 1, 'executed', ''

        with patch.object(replay, '_worker', worker):
            report = replay.rehearse(self.root, ['one.ipynb', 'two.ipynb'])
        self.assertEqual(report['status'], 'blocked')
        self.assertIn('one.ipynb', report['blockers'][0])
        self.assertEqual(report['runs'][0]['sha256'], sha256(before).hexdigest())

    def test_timeout_and_premature_worker_exits(self):
        with patch.object(subprocess, 'run', side_effect=[subprocess.TimeoutExpired('worker', 1),
                          subprocess.CompletedProcess([], 0), subprocess.CompletedProcess([], 9)]):
            for expected in (None, 0, 9):
                report = replay.rehearse(self.root, ['one.ipynb'])
                self.assertEqual(report['status'], 'blocked')
                self.assertEqual(report['runs'][0]['exit_code'], expected)

    @kernel
    def test_fresh_interpreter_cwd_and_unchanged_notebooks(self):
        one = self.note('one.ipynb', 'import builtins\nbuiltins.lesson_state = 7\nx = 3',
                        'assert x == 3\nopen("sentinel", "w").close()\nprint("withheld")\n'
                        'import os\nos.write(1, b"withheld")')
        two = self.note('two.ipynb', 'import builtins, os\nassert not hasattr(builtins, "lesson_state")\n'
                        'assert "x" not in globals() and not os.path.exists("sentinel")')
        report = replay.rehearse(self.root, ['one.ipynb', 'two.ipynb'])
        self.assertEqual(report['status'], 'executed', report)
        self.assertEqual(report['blockers'], [])
        self.assertNotIn('withheld', json.dumps(report))
        self.assertEqual(report['runs'][0]['code_cell_ids'], ['cell-0', 'cell-1'])
        self.assertEqual([run['executed_code_cells'] for run in report['runs']], [2, 1])
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()},
                         {'one.ipynb': one, 'two.ipynb': two})

    @kernel
    def test_cell_failure_preserves_progress_without_exception_text(self):
        self.note('one.ipynb', 'pass', 'raise SystemExit("withheld")', 'pass')
        report = replay.rehearse(self.root, ['one.ipynb'])
        self.assertEqual(report['status'], 'blocked')
        self.assertEqual(report['runs'][0]['executed_code_cells'], 1)
        self.assertIn('cell-1', report['blockers'][0])
        self.assertNotIn('withheld', json.dumps(report))

    @kernel
    def test_clean_process_exit_without_a_receipt_is_blocked(self):
        self.note('one.ipynb', 'import os\nos._exit(0)')
        report = replay.rehearse(self.root, ['one.ipynb'])
        self.assertEqual(report['status'], 'blocked', report)
        self.assertEqual(report['runs'][0]['exit_code'], 0)

    @kernel
    def test_missing_notebook_dependency(self):
        self.note('one.ipynb', 'import missing_lesson_module_for_test')
        report = replay.rehearse(self.root, ['one.ipynb'])
        self.assertEqual(report['status'], 'unavailable', report)
        self.assertIn('missing_lesson_module_for_test', report['blockers'][0])



@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ('nbclient', 'nbformat', 'ipykernel')),
                     'Install course notebook dependencies')
class TrustedControllerTests(unittest.TestCase):
    def test_empty_or_incomplete_receipt_even_for_markdown_ending(self):
        import course_kernel
        book = dict(nbformat=4, nbformat_minor=5, metadata={}, cells=[
            dict(id='start', cell_type='code', metadata={}, source='pass', outputs=[], execution_count=None),
            dict(id='last', cell_type='markdown', metadata={}, source='Done')])
        for text in ('', '[0,"executed",""]', '[true,"executed",""]', '[1,"blocked",""]'):
            with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, text)):
                with self.assertRaises((RuntimeError, ValueError)):
                    course_kernel.execute_notebook(book, Path('.'), trusted_inprocess=True)

    def test_request_cannot_select_its_kernel(self):
        import course_kernel
        with patch.object(course_kernel, 'execute_notebook') as execute:
            course_kernel.main(dict(notebooks={'student': {}}, probes={}, trusted_inprocess=True))
            self.assertIs(execute.call_args.kwargs['trusted_inprocess'], False)


if __name__ == '__main__':
    unittest.main()
