"""Keep GStack's native dispatch inside explicit repository test paths."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gstack_test_dispatch as dispatch


class TestGStackDispatch(unittest.TestCase):
    def test_all_exact_controller_test_paths_dispatch_to_node(self):
        files = [".github/scripts/grace-approval-gate.test.cjs",
                 ".github/scripts/grace-candidate-gate.test.cjs",
                 ".github/scripts/grace-live-runner.test.cjs"]
        with patch.object(dispatch.subprocess, "run") as run:
            dispatch.main(files)
            run.assert_called_once_with(["node", "--test", *files], cwd=ROOT, check=True)

    def test_actual_mixed_selection_preserves_native_runners(self):
        files = [".github/scripts/grace-candidate-gate.test.cjs",
                 "tests/course_cli.test.mjs", "tests/test_course_ci.py",
                 "tests/test_course_execution.py", "tests/test_published_notebook_validator.py"]
        with patch.object(dispatch.subprocess, "run") as run:
            dispatch.main(files)
            self.assertEqual(run.call_count, 2)
            run.assert_any_call([sys.executable, "-B", "-m", "unittest", "-v", *files[2:]],
                                cwd=ROOT, check=True)
            run.assert_any_call(["node", "--test", *files[:2]], cwd=ROOT, check=True)

    def test_refuse_non_test_paths_substitutions_aliases_and_traversal(self):
        for name in [".github/scripts/grace-candidate-gate.cjs",
                     ".github/scripts/grace-other.test.cjs",
                     ".github/scripts/grace-candidate-gate.test.cjs\n",
                     "./.github/scripts/grace-candidate-gate.test.cjs",
                     "tests/../.github/scripts/grace-candidate-gate.test.cjs",
                     ".github/workflows/grace-maintainer-live.yml",
                     "tests/course_cli.test.mjs/../test_course_ci.py",
                     "/etc/passwd", "tests/no-such.test.mjs"]:
            with self.subTest(name=name), patch.object(dispatch.subprocess, "run") as run:
                with self.assertRaises(ValueError):
                    dispatch.main(["tests/test_course_ci.py", name])
                run.assert_not_called()

    def test_refuse_duplicate_or_empty_selection(self):
        for names in ([], ["tests/test_course_ci.py"] * 2):
            with self.subTest(names=names), patch.object(dispatch.subprocess, "run") as run:
                with self.assertRaises(ValueError):
                    dispatch.main(names)
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
