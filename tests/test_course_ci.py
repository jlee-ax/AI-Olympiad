"""Run course CI routing against local Git histories, without a Docker daemon."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import course_ci

LESSON = 'lessons/week04/week04_classification.ipynb'
BANK = 'lessons/week04/review/'
KERNEL = 'tools/course_kernel.py'


class PublishedCourseTests(unittest.TestCase):
    def test_week_one_release_still_matches_its_frozen_review(self):
        result = subprocess.run([sys.executable, '-B', 'lessons/week01/validate_bundle.py'],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'], 'current')


class CourseCITests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / 'checkout'
        self.root.mkdir()
        self.git('init', '-q', '-b', 'main', '--object-format=sha1')
        shutil.copytree(ROOT / 'curriculum', self.root / 'curriculum')
        self.write(KERNEL, 'fixture')
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(
            ['git', '-c', 'user.name=Test', '-c', 'user.email=ci@example.invalid',
             '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', *args],
            cwd=self.root, text=True).strip()

    def write(self, name, data='material'):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(data, encoding='utf-8')

    def commit(self):
        self.git('add', '--all')
        self.git('commit', '-qm', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def push(self, before=None):
        return course_ci.changed_materials(self.root, 'push', {
            'before': before or self.base, 'after': self.git('rev-parse', 'HEAD')})

    def run_route(self, before):
        event = self.root.parent / 'event'
        event.write_text(json.dumps({'before': before, 'after': self.git('rev-parse', 'HEAD')}))
        output = self.root.parent / 'output'
        output.write_text('')
        log = io.StringIO()
        with patch.object(course_ci, 'ROOT', self.root), contextlib.redirect_stdout(log), patch.dict(
                os.environ, GITHUB_EVENT_NAME='push', GITHUB_EVENT_PATH=str(event), GITHUB_OUTPUT=str(output)):
            status = course_ci.main()
        return status, output.read_text(), log.getvalue()

    def test_published_bank_and_lesson_use_static_checks_and_reject_stale_material(self):
        shutil.copytree(ROOT / BANK, self.root / BANK)
        bank = self.commit()
        code, output, log = self.run_route(self.base)
        self.assertEqual((code, output), (0, 'materials_only=true\n'), log)
        self.assertIn('"scope": "review"', log)
        self.assertIn('"status": "not_run"', log)
        for path in (ROOT / 'lessons/week04').glob('*.ipynb'):
            shutil.copy(path, self.root / 'lessons/week04')
        books = self.commit()
        code, output, log = self.run_route(bank)
        self.assertEqual((code, output), (0, 'materials_only=true\n'), log)
        self.assertIn('"scope": "lesson"', log)
        self.assertIn('"scope": "both"', self.run_route(self.base)[2])
        manifest = BANK + 'review_manifest.json'
        record = json.loads((self.root / manifest).read_text())
        record['question_count'] += 1
        self.write(manifest, json.dumps(record))
        self.commit()
        code, output, log = self.run_route(books)
        self.assertEqual((code, output), (1, ''), log)

    def test_large_mixed_change_and_private_dependencies_keep_docker(self):
        for i in range(305):
            self.write(f'lessons/week04/part_{i}.html')
        self.commit()
        self.assertEqual(len(self.push()[4]), 305)
        for path in (KERNEL, 'tools/course.mjs', 'tools/course_assess.mjs', 'tools/course_generate.mjs',
                     'tools/course_authoring.mjs', 'tools/course_learning.mjs', 'tests/course_cli.test.mjs',
                     'skills/koai-evaluate/SKILL.md', 'lessons/week02/build_week02.py',
                     'reviews/course-reconstruction-20261111/independent-ten-week-source-audit.md',
                     '.github/workflows/course-harness.yml'):
            with self.subTest(path=path):
                before = self.git('rev-parse', 'HEAD')
                self.write(path, 'changed')
                self.commit()
                self.assertEqual(self.push(before), {})
                self.assertEqual(self.push(), {})
        self.assertEqual(self.run_route(self.base)[:2], (0, ''))

    def test_rename_symlink_and_bound_source_are_not_material_only(self):
        target = self.root / LESSON
        target.parent.mkdir(parents=True)
        (self.root / KERNEL).rename(target)
        renamed = self.commit()
        self.assertEqual(self.push(), {})
        (target.parent / 'link.html').symlink_to(target.name)
        self.commit()
        self.assertEqual(self.push(renamed), {})
        self.write('curriculum/course-harness.json', json.dumps({'sources': {'primary': {'file': LESSON}}}))
        binding = self.commit()
        self.write(LESSON, 'updated')
        self.commit()
        self.assertEqual(self.push(binding), {})

    def test_pull_request_with_diverged_base_and_changed_merge(self):
        self.git('switch', '-qc', 'topic')
        self.write(LESSON)
        tip = self.commit()
        self.git('switch', '-q', 'main')
        self.write(KERNEL, 'base moved')
        base = self.commit()
        self.git('merge', '--no-ff', '-qm', 'merge with updated base', 'topic')
        payload = {'pull_request': {'base': {'sha': base}, 'head': {'sha': tip}}}
        self.assertEqual(course_ci.changed_materials(self.root, 'pull_request', payload), {4: {LESSON}})
        self.git('switch', '-qc', 'separate-merge', base)
        self.git('merge', '--no-ff', '--no-commit', '-q', 'topic')
        self.write(KERNEL, 'new merge result')
        self.commit()
        self.assertEqual(course_ci.changed_materials(self.root, 'pull_request', payload), {})

    def test_unavailable_or_ambiguous_events_default_to_full(self):
        self.assertEqual(self.push(), {})
        for before in ('0' * 40, 'a' * 40, 'refs/heads/main'):
            self.assertEqual(self.run_route(before)[:2], (0, ''))
        event = self.root.parent / 'event'
        event.write_text('bad data')
        self.assertEqual(course_ci.select(self.root, 'push', event), {})
        for name in ('merge_group', 'pull_request', 'push', 'unrecognized'):
            event.write_text('{}')
            self.assertEqual(course_ci.select(self.root, name, event), {})


if __name__ == '__main__':
    unittest.main()
