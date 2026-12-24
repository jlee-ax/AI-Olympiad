"""Run named repository tests using their native test runners, never shell evaluation."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# GStack's trusted dependency selection can include these exact controller
# tests along with normal tests/. Never accept arbitrary .github scripts.
GRACE_TESTS = frozenset({
    ".github/scripts/grace-approval-gate.test.cjs",
    ".github/scripts/grace-candidate-gate.test.cjs",
    ".github/scripts/grace-live-runner.test.cjs",
})


def main(paths):
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("Specify unique repository test paths")
    python, node = [], []
    for name in paths:
        target = ROOT / name
        ordinary = name.startswith("tests/") and target.parent == ROOT / "tests"
        controller = name in GRACE_TESTS
        if (not (ordinary or controller) or target.relative_to(ROOT).as_posix() != name
                or target.is_symlink() or not target.is_file() or target.resolve() != target):
            raise ValueError("Invalid test path")
        if ordinary and target.name.startswith("test_") and target.suffix == ".py":
            python.append(name)
        elif controller or (ordinary and target.name.endswith(".test.mjs")):
            node.append(name)
        else:
            raise ValueError("Unsupported test runner")
    if python:
        subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", *python], cwd=ROOT, check=True)
    if node:
        subprocess.run(["node", "--test", *node], cwd=ROOT, check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
