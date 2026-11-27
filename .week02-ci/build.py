"""Execute the exact public Week 2 manuscripts and return only allowlisted files."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import nbformat
from nbclient import NotebookClient

LESSON = Path("lessons/week02")
ROOT = Path.cwd()
TEMP = Path(os.environ["RUNNER_TEMP"]) / "week02-public"
TEMP.mkdir()
MAIN = "week02_prediction_evaluation"
TEMPORAL = "week02_temporal_preprocessing"


def run(*args, stdout=None):
    process = subprocess.run(args, check=True, text=True, stdout=stdout)
    return process.stdout


def notebook(stem):
    return LESSON / (stem + ".ipynb")


def execute(stem, source):
    import copy
    book = nbformat.read(source, as_version=4)
    cells = copy.deepcopy([(c.id, c.cell_type, c.source) for c in book.cells])
    answer_id = "4cfbd70e" if stem == MAIN else "46cc245a"
    idx, = [i for i, c in enumerate(book.cells) if c.id == answer_id]
    exercise = book.cells.pop(idx)
    assert exercise.cell_type == "code" and not exercise.outputs
    assert all(not line.strip() or line.lstrip().startswith("#") for line in exercise.source.splitlines())
    exercise.execution_count = None
    for c in book.cells:
        if c.cell_type == "code":
            c.outputs, c.execution_count = [], None
    book.cells.insert(0, nbformat.v4.new_code_cell("%matplotlib inline"))
    with tempfile.TemporaryDirectory() as working:
        NotebookClient(book, timeout=180, kernel_name="python3", record_timing=False,
                       resources={"metadata": {"path": working}}).execute()
    book.cells.pop(0)
    for c in book.cells:
        if c.cell_type == "code":
            c.execution_count -= 1
    book.cells.insert(idx, exercise)
    assert cells == [(c.id, c.cell_type, c.source) for c in book.cells]
    assert not exercise.outputs and exercise.execution_count is None
    nbformat.validate(book)
    path = notebook(stem)
    nbformat.write(book, path)
    html = path.with_suffix(".html")
    html.unlink()
    run(sys.executable, "-B", str(LESSON / "render_week02.py"), "render",
        str(path), "--output", str(html))
    return len(book.cells), len([c for c in book.cells if c.cell_type == "code"]) - 1


def emit(paths):
    for name in paths:
        data = Path(name).read_bytes()
        destination = TEMP / name
        destination.parent.mkdir(exist_ok=True, parents=True)
        destination.write_bytes(data)
        print("W2_PUBLIC_BEGIN", name, len(data), hashlib.sha256(data).hexdigest(),
              run("git", "hash-object", "--", name, stdout=subprocess.PIPE).strip(), flush=True)
        for idx, part in enumerate(range(0, len(data), 6144)):
            print("W2_PUBLIC_DATA", name, idx, base64.b64encode(data[part:part+6144]).decode())
        print("W2_PUBLIC_END", name)


with tempfile.TemporaryDirectory() as work:
    source = Path(work) / (MAIN + ".ipynb")
    run(sys.executable, "-B", str(LESSON / "build_week02.py"), "--output", str(source))
    counts = {MAIN: execute(MAIN, source), TEMPORAL: execute(TEMPORAL, notebook(TEMPORAL))}
run(sys.executable, "-B", str(LESSON / "build_week02.py"), "--check-source", str(notebook(MAIN)))
main_checks = json.loads(run(sys.executable, "-B", str(LESSON / "teacher_validate_week02.py"),
                             stdout=subprocess.PIPE))
# The separate renderer above is what created the distributed HTML.
main_checks.pop("artifacts")
main_checks.pop("output_directory")
main_checks.pop("html_math_rendering")
main_checks["artifact_mode"] = "distributed files independently checked in Chromium"
main_checks["distribution"] = json.loads(run(sys.executable, "-B", str(LESSON / "render_week02.py"),
                                             "check-browser", str(LESSON), stdout=subprocess.PIPE))
main_checks["executed_worked_cells"] = counts
main_checks["main_source_sha256"] = main_checks.pop("input_sha256")
main_checks["two_contracts"] = json.loads(run(sys.executable, "-B", str(LESSON / "teacher_validate_contracts.py"),
                                              stdout=subprocess.PIPE))
main_checks["run"] = os.environ["GITHUB_RUN_ID"]
(LESSON / "validation.json").write_text(json.dumps(main_checks, ensure_ascii=False, indent=2) + "\n")
report = Path(os.environ["RUNNER_TEMP"]) / "temporal.json"
run(sys.executable, "-B", str(LESSON / "validate_week02_temporal_preprocessing.py"), "--write", str(report),
    stdout=subprocess.DEVNULL)
shutil.copyfile(report, LESSON / "week02_temporal_preprocessing_validation.json")

emit([
    "curriculum/course-harness.json", "curriculum/course-task-readings.json",
    *[str(LESSON / name) for name in ("build_week02.py", "teacher-notes.md", "teacher_validate_week02.py",
        "teacher_validate_contracts.py", "validation.json", "week02_temporal_preprocessing_validation.json",
        MAIN + ".ipynb", MAIN + ".html", TEMPORAL + ".ipynb", TEMPORAL + ".html")],
])
