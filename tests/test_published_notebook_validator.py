"""Test selection/validation controls without executing published student work."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ci_validate_published_notebooks as validator


class SelectionTests(unittest.TestCase):
    def test_changed_published_week_is_selected(self):
        with patch.object(validator, "published_weeks", return_value={"week01","week05"}), \
             patch.object(validator, "changes", return_value={"lessons/week01/a.ipynb","tools/course_kernel.py"}):
            self.assertEqual(validator.select({"before":"a"*40,"after":"b"*40},"push")["weeks"],["week01"])

    def test_gate_change_triggers_real_w5_smoke(self):
        with patch.object(validator, "published_weeks", return_value={"week01","week05"}), \
             patch.object(validator, "changes", return_value={"tools/ci_validate_published_notebooks.py"}):
            self.assertEqual(validator.select({"before":"a"*40,"after":"b"*40},"push")["weeks"],["week05"])

    def test_unknown_event_fails_closed_to_all_published_weeks(self):
        with patch.object(validator, "published_weeks", return_value={"week01","week05"}):
            self.assertEqual(validator.select({}, "unknown")["weeks"], ["week01","week05"])

    def test_pr_union_compares_both_merge_and_fork_diffs(self):
        with patch.object(validator,"published_weeks",return_value={"week01","week02","week05"}), \
             patch.object(validator.subprocess,"check_output",side_effect=["c"*40,"d"*40]), \
             patch.object(validator,"changes",side_effect=[{"lessons/week01/a.ipynb"},{"lessons/week02/b.ipynb"}]):
            event={"pull_request":{"base":{"sha":"a"*40},"head":{"sha":"b"*40}}}
            self.assertEqual(validator.select(event,"pull_request")["weeks"],["week01","week02"])

    def test_reject_path_escape(self):
        with self.assertRaisesRegex(ValueError,"Invalid published notebook selection"):
            validator.execute({"weeks":["../week01"]})

    def test_unrelated_changes_leave_published_weeks_empty(self):
        with patch.object(validator, "published_weeks", return_value={"week05"}), \
             patch.object(validator, "changes", return_value={"tools/course_kernel.py"}):
            self.assertEqual(validator.select({"before":"a"*40,"after":"b"*40},"push")["weeks"],[])


if __name__ == "__main__":
    unittest.main()
