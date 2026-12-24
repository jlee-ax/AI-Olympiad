"""Run published notebooks in independent fresh kernels without modifying sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WEEK = re.compile(r"week(?:0[1-9]|10)")
GATE_FILES = {".github/workflows/notebook-validation.yml",
              "tools/ci_validate_published_notebooks.py",
              "ci/notebook-validation-requirements.in",
              "ci/notebook-validation-requirements.txt"}
FORBIDDEN_TAGS = {"skip-execution", "raises-exception"}
SHA = re.compile(r"[0-9a-f]{40}")


def published_weeks():
    return {p.name for p in (ROOT / "lessons").iterdir()
            if p.is_dir() and WEEK.fullmatch(p.name) and any(p.rglob("*.ipynb"))}


def changes(base, head):
    if not (isinstance(base, str) and isinstance(head, str)
            and SHA.fullmatch(base) and SHA.fullmatch(head) and base != "0" * 40):
        raise ValueError("Missing trustworthy diff endpoints")
    return set(subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, head, "--"],
        cwd=ROOT).decode("utf-8").split("\0")) - {""}


def select_weeks(event, kind):
    published = published_weeks()
    try:
        if kind == "push":
            paths = changes(event["before"], event["after"])
        elif kind == "merge_group":
            paths = changes(event["merge_group"]["base_sha"], event["merge_group"]["head_sha"])
        else:
            raise ValueError("Unknown event")
    except (KeyError, ValueError, subprocess.CalledProcessError):
        return {"weeks": sorted(published), "reason": "full validation: missing or inaccessible event diff"}
    selected = {p.split("/")[1] for p in paths
                if p.startswith("lessons/") and len(p.split("/")) >= 3 and p.split("/")[1] in published}
    if GATE_FILES.intersection(paths):
        selected.add("week05")  # actual three published W5 notebooks, a bootstrap smoke suite
    return {"weeks": sorted(selected & published),
            "reason": "changed published weeks and W5 smoke on gate changes"}


def select(event, kind):
    # Use immutable checkout SHA for PR merge result and union tip-side changes.
    if kind == "pull_request":
        try:
            base = event["pull_request"]["base"]["sha"]
            tip = event["pull_request"]["head"]["sha"]
            checkout = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
            ancestor = subprocess.check_output(["git","merge-base",base,tip],cwd=ROOT,text=True).strip()
            paths = changes(base, checkout) | changes(ancestor, tip)
            available = published_weeks()
            weeks = {p.split("/")[1] for p in paths if p.startswith("lessons/") and len(p.split("/")) >= 3}
            if GATE_FILES.intersection(paths):
                if "week05" not in available:
                    raise ValueError("Bootstrap W5 notebooks absent")
                weeks.add("week05")
            return {"weeks": sorted(weeks & available),
                    "reason": "PR merge and fork diff, plus W5 smoke on gate change"}
        except (KeyError, ValueError, subprocess.CalledProcessError):
            return {"weeks": sorted(published_weeks()), "reason": "full validation: unverifiable PR diff"}
    return select_weeks(event, kind)


def verify_notebook(path, week):
    import nbformat
    from nbclient import NotebookClient
    root = ROOT / "lessons" / week
    source = path.read_bytes()
    if any(p.is_symlink() for p in (root, *root.rglob("*"))):
        raise ValueError("Symlink in published week")
    original = hashlib.sha256(source).hexdigest()
    note = nbformat.reads(source.decode("utf-8"), as_version=4)
    nbformat.validate(note)
    code = []
    for cell in note.cells:
        if FORBIDDEN_TAGS.intersection(cell.get("metadata", {}).get("tags", [])):
            raise ValueError("Reserved execution tag")
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
            if cell.source.strip():
                code.append(cell)
    with tempfile.TemporaryDirectory(prefix="koai-week-") as tmp:
        work = Path(tmp) / week
        shutil.copytree(root, work)
        local = work / path.relative_to(root)
        # Fresh kernel for every notebook; never save computed teacher outputs.
        NotebookClient(note, kernel_name="python3", timeout=240, allow_errors=False,
                       force_raise_errors=True, resources={"metadata":{"path":str(local.parent)}}).execute()
    if any(type(cell.execution_count) is not int or
           any(out.get("output_type") == "error" for out in cell.outputs) for cell in code):
        raise ValueError("Incomplete or erroneous code cell execution")
    if path.read_bytes() != source:
        raise ValueError("Source notebook mutated")
    return {"path": str(path.relative_to(ROOT)), "code_cells": len(code), "sha256": original}


def execute(selection):
    weeks = selection.get("weeks")
    if (not isinstance(weeks, list) or any(not isinstance(w, str) or not WEEK.fullmatch(w) for w in weeks)
            or len(set(weeks)) != len(weeks) or not set(weeks).issubset(published_weeks())):
        raise ValueError("Invalid published notebook selection")
    results = []
    for week in sorted(weeks):
        for notebook in sorted((ROOT / "lessons" / week).rglob("*.ipynb")):
            # Avoid emitting kernel output, source, traceback or teacher answers.
            try:
                results.append(verify_notebook(notebook, week))
            except Exception as error:
                raise SystemExit(f"Notebook validation failed: {notebook.relative_to(ROOT)} ({type(error).__name__})") from None
    return {"status": "success", "selection": selection, "notebooks": results,
            "code_cells": sum(result["code_cells"] for result in results)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--select", action="store_true")
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()
    if args.select == bool(args.selection):
        parser.error("Specify exactly one mode")
    if args.select:
        print(json.dumps(select(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()),
                                os.environ["GITHUB_EVENT_NAME"]), sort_keys=True))
    else:
        print(json.dumps(execute(json.loads(args.selection.read_text())), sort_keys=True))
