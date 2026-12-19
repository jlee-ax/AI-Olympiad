"""Opt-in local replay of trusted Python notebooks. The child has user privileges.

A temporary directory and fresh interpreter isolate ordinary notebook state only.
This never grades answers, invokes a private evaluator or grants acceptance.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if __package__:
    from .discovery_loop import local_file, pairs, strings
elif __name__ != "__main__":
    from discovery_loop import local_file, pairs, strings


TIMEOUT = 180  # wall seconds per notebook, including kernel startup


def _execute(raw, *, probe=False):
    """Only the development controller requests its final synthetic probe stream."""
    stream = None
    completed, where = 0, ''
    try:
        import nbformat
        from ipykernel.inprocess.manager import InProcessKernelManager

        book = nbformat.reads(raw.decode('utf-8'), as_version=nbformat.NO_CONVERT)
        nbformat.validate(book)
        manager = InProcessKernelManager()
        manager.start_kernel()
        try:
            for index, cell in enumerate(book.cells):
                if cell.cell_type == 'code':
                    where = f'{cell.id}: '
                    if probe and index == len(book.cells) - 1:
                        from IPython.utils.capture import capture_output
                        with capture_output() as stream:
                            result = manager.kernel.shell.run_cell(cell.source, store_history=False)
                    else:
                        result = manager.kernel.shell.run_cell(cell.source, store_history=False)
                    if not result.success:
                        raise result.error_before_exec or result.error_in_exec
                    completed += 1
                    where = ''
        finally:
            manager.shutdown_kernel()
    except ImportError as exc:
        name = exc.name if re.fullmatch(r'[\w.]+', exc.name or '') else 'module'
        return completed, 'unavailable', where + 'cannot import ' + name
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        return completed, 'blocked', where + type(exc).__name__
    receipt = completed, 'executed', ''
    return (*receipt, stream.stdout) if stream is not None else receipt


def _worker(raw):
    with tempfile.TemporaryDirectory(prefix='lesson-rehearsal-') as tmp:
        env = {k: os.environ[k] for k in ('PATH', 'PYTHONPATH', 'SYSTEMROOT', 'LD_LIBRARY_PATH',
                                         'LANG', 'LC_ALL', 'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS',
                                         'MKL_NUM_THREADS') if k in os.environ}
        env.update(HOME=tmp, USERPROFILE=tmp, TMPDIR=tmp, MPLBACKEND='Agg', PYTHONDONTWRITEBYTECODE='1')
        proc = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--worker'],
                              input=raw, cwd=tmp, env=env, timeout=TIMEOUT,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if proc.returncode or not proc.stdout:
            return proc.returncode, 0, 'blocked', 'worker exited without completing'
        count, status, reason = json.loads(proc.stdout)
        return proc.returncode, count, status, reason


def _read(root, name):
    path = local_file(root, name)
    if path != root / name or path.suffix != '.ipynb':
        raise ValueError('Expected a regular .ipynb file without symlinks or traversal')
    return path.read_bytes()


def _code_ids(raw):
    # Check original IDs before nbformat can silently repair them.
    book = json.loads(raw, object_pairs_hook=pairs)
    cells = book['cells']
    ids = strings([c['id'] for c in cells], 'cell IDs', nonempty=True)
    meta = book['metadata']
    if (book['nbformat'] != 4 or any(not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', i) for i in ids)
            or meta.get('kernelspec', {}).get('language', 'python').lower() != 'python'
            or meta.get('language_info', {}).get('name', 'python').lower() != 'python'):
        raise ValueError('Expected a Python v4 notebook with valid IDs')
    return strings([c['id'] for c in cells if c['cell_type'] == 'code'], 'code cells', nonempty=True)


def rehearse(root: Path, names: list[str]) -> dict:
    """Run explicit, self-contained copies in order. The notebooks are never saved."""
    runs, blockers = [], []
    report = dict(status='blocked', blockers=blockers, runs=runs,
                  method='fresh InProcessKernelManager in a separate Python process per notebook',
                  limit='Trusted local execution only. No sandbox, answer checks or acceptance.')
    name = 'notebooks'
    try:
        root = Path(root).resolve(strict=True)
        copies = {}
        strings(names, 'notebooks', nonempty=True)
        if len(set(map(Path, names))) != len(names):
            raise ValueError('Duplicate notebook')
        for name in names:
            raw = _read(root, name)
            copies[name] = raw, _code_ids(raw)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
        blockers.append(f'{name}: expected distinct root-relative Python .ipynb files with unique cell IDs and code')
        return report

    for name, (raw, ids) in copies.items():
        run = dict(path=name, sha256=sha256(raw).hexdigest(), code_cell_ids=ids, code_cells=len(ids),
                   status='blocked', executed_code_cells=0, exit_code=None)
        runs.append(run)
        try:
            exit_code, count, status, reason = _worker(raw)
            if (type(count) is not int or not 0 <= count <= len(ids) or status not in ('executed', 'unavailable', 'blocked')
                    or not isinstance(reason, str)):
                raise ValueError('Invalid worker receipt')
            if status == 'executed' and count != len(ids):
                status, reason = 'blocked', 'incomplete execution'
            run.update(exit_code=exit_code, executed_code_cells=count, status=status)
            if status != 'executed':
                blockers.append(f'{name}: {reason}')
        except subprocess.TimeoutExpired:
            blockers.append(f'{name}: timed out after {TIMEOUT}s')
        except (OSError, ValueError, TypeError):
            blockers.append(f'{name}: could not start worker or read progress')

    # Recheck the entire batch, including earlier notebooks, after the last child.
    for run in runs:
        name = run['path']
        try:
            if _read(root, name) == copies[name][0]:
                continue
        except (OSError, ValueError, RuntimeError):
            pass
        run['status'] = 'blocked'
        blockers.append(f'{name}: original changed or disappeared during rehearsal')
    if not blockers:
        report['status'] = 'executed'
    elif all(run['status'] != 'blocked' for run in runs):
        report['status'] = 'unavailable'
    return report


if __name__ == '__main__' and sys.argv[1:] in (['--worker'], ['--probe']):
    # Reserve the reply pipe, then discard stdout at the OS level, including
    # native library writes. The parent already sends stderr to the null device.
    with os.fdopen(os.dup(1), 'w', encoding='utf-8') as reply:
        os.dup2(2, 1)
        json.dump(_execute(sys.stdin.buffer.read(), probe=sys.argv[1] == '--probe'), reply)
