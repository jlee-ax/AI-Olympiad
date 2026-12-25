"""Execute the generated student notebooks and the independent numeric probes.

Run in an isolated worker containing Jupyter, a Python kernel and the public
course dependencies. The controller sends inputs only; expected answers remain
outside this process. Stdout is reserved for one JSON response.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import nbformat
from nbclient import NotebookClient


SKIP_EXECUTION_TAG = "skip-execution"
EXECUTION_OVERRIDE_TAGS = frozenset({SKIP_EXECUTION_TAG, "raises-exception"})


def execute_notebook(notebook, directory, *, trusted_inprocess=False, probe=False):
    nb = nbformat.from_dict(copy.deepcopy(notebook))
    nbformat.validate(nb)
    # A code cell must not opt out of the execution/exception contract through
    # nbclient metadata. Keep this check common to both execution backends.
    for cell in nb.cells:
        if cell.cell_type == "code":
            overrides = EXECUTION_OVERRIDE_TAGS.intersection(cell.metadata.get("tags", []))
            if overrides:
                raise ValueError("Notebook code cell has an execution override tag: "
                                 + ", ".join(sorted(overrides)))
    if trusted_inprocess:
        # Never retry a failed native execution here. Selection is explicit and
        # outside the notebook request, restricted by the controller profile.
        worker = Path(__file__).resolve().with_name('lesson_rehearsal.py')
        child = subprocess.run([sys.executable, '-I', str(worker), '--probe' if probe else '--worker'],
                               input=json.dumps(nb, allow_nan=False), text=True, cwd=directory,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=180)
        receipt = json.loads(child.stdout)
        expected = sum(c.cell_type == 'code' for c in nb.cells)
        if (not isinstance(receipt, list) or len(receipt) != 3 + int(probe)
                or type(receipt[0]) is not int or receipt[:3] != [expected, 'executed', '']):
            raise RuntimeError('Missing or incomplete trusted worker receipt')
        if probe:
            nb.cells[-1].outputs = [nbformat.v4.new_output('stream', name='stdout', text=receipt[3])]
        return nb
    client = NotebookClient(
        nb, kernel_name="python3", timeout=int(os.environ.get("COURSE_CELL_TIMEOUT", "90")),
        allow_errors=False, force_raise_errors=True, skip_cells_with_tag=SKIP_EXECUTION_TAG,
        resources={"metadata": {"path": str(directory)}},
    )
    client.execute(cwd=str(directory))
    return nb


def _execute_fresh_notebook(notebook, *, trusted_inprocess=False, probe=False):
    # Separate the working directory AND its immediate relative parent.
    # Remove ordinary artifacts before the next book/probe starts. This is
    # reproducibility isolation, not a filesystem security sandbox.
    with tempfile.TemporaryDirectory(prefix="course-notebook-") as tmp:
        directory = Path(tmp) / "work"
        directory.mkdir()
        return execute_notebook(notebook, directory, trusted_inprocess=trusted_inprocess, probe=probe)


def main(request, *, trusted_inprocess=False):
    outputs = {}
    for nb in request["notebooks"].values():
        _execute_fresh_notebook(nb, trusted_inprocess=trusted_inprocess)
    for name, probe in request["probes"].items():
        function = probe["entrypoint"]
        if not function.isascii() or not function.isidentifier():
            raise ValueError("Invalid assessment function")
        nb = nbformat.from_dict(copy.deepcopy(request["teacher"]))
        marker = "COURSE_RESULT_" + uuid.uuid4().hex
        data = json.dumps(probe["inputs"], allow_nan=False, ensure_ascii=True)
        code = (
            "import json as _course_json\n"
            f"_course_in = _course_json.loads({data!r})\n"
            f"_course_out = [{function}(v) for v in _course_in]\n"
            f"print({marker!r} + _course_json.dumps(_course_out, allow_nan=False))"
        )
        nb.cells.append(nbformat.v4.new_code_cell(code))
        result = _execute_fresh_notebook(nb, trusted_inprocess=trusted_inprocess, probe=True)
        text = "".join(o.get("text", "") for o in result.cells[-1].outputs if o.output_type == "stream")
        lines = [line[len(marker):] for line in text.splitlines() if line.startswith(marker)]
        if len(lines) != 1:
            raise ValueError("No unique probe output")
        outputs[name] = json.loads(lines[0])
    return {"ok": True, "output": outputs}


if __name__ == "__main__":
    try:
        result = main(json.load(sys.stdin), trusted_inprocess=sys.argv[1:] == ["--trusted-inprocess"])
    except Exception as exc:
        result = {"ok": False, "diagnostic": type(exc).__name__}
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
