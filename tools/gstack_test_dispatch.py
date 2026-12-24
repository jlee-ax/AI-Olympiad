"""Run named repository tests using their native test runners, never shell evaluation."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main(paths):
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("Specify unique repository test paths")
    python, node = [], []
    for name in paths:
        target = ROOT / name
        if (not name.startswith("tests/") or target.relative_to(ROOT).as_posix() != name
                or target.is_symlink() or not target.is_file() or target.resolve() != target
                or target.parent != ROOT / "tests"):
            raise ValueError("Invalid test path")
        if target.name.startswith("test_") and target.suffix == ".py":
            python.append(name)
        elif target.name.endswith(".test.mjs"):
            node.append(name)
        else:
            raise ValueError("Unsupported test runner")
    if python:
        subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", *python], cwd=ROOT, check=True)
    if node:
        subprocess.run(["node", "--test", *node], cwd=ROOT, check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
