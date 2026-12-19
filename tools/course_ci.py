"""Prove a change contains only published materials before omitting private CI."""
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MATERIAL = re.compile(
    r'lessons/week(0[1-9]|10)/'
    r'(?:[\w-]+\.(?:ipynb|html|md|markdown|txt)|reference/[\w-]+\.ipynb|'
    r'review/(?:[\w-]+\.ipynb|review_manifest\.json))'
)


def changed_materials(root, event, payload):
    """Read the actual checkout, including both sides of renames. Uncertainty means full CI."""
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.PIPE)

    def sha(value):
        if not re.fullmatch('[0-9a-f]{40}', value) or value == '0' * 40:
            raise ValueError('Missing comparison commit')
        return value

    head = git('rev-parse', 'HEAD').decode().strip()
    if event == 'push':
        if sha(payload['after']) != head:
            return {}
        comparisons = [(sha(payload['before']), head)]
    elif event == 'pull_request':
        pr = payload['pull_request']
        base, tip = sha(pr['base']['sha']), sha(pr['head']['sha'])
        # checkout@v4 checks out the pull request merge. Check both the proposed
        # changes and the merge result, even when the base branch has advanced.
        if git('show', '-s', '--format=%P', head).decode().split() != [base, tip]:
            return {}
        fork, = git('merge-base', '--all', base, tip).decode().split()
        comparisons = [(fork, tip), (base, head)]
    else:
        return {}

    # loadCourse() can read source excerpts outside curriculum/, including
    # future plan inputs that might themselves be published lesson files.
    design = json.loads((root / 'curriculum/course-harness.json').read_text(encoding='utf-8'))
    contract = json.loads((root / 'curriculum/contract.json').read_text(encoding='utf-8'))
    protected = {(root / src['file']).resolve() for src in design['sources'].values()}
    protected.add((root / contract['baseline']['path']).resolve())

    materials = {}
    for before, after in comparisons:
        raw = git('diff', '--raw', '-z', '--no-renames', '--no-ext-diff', '--ignore-submodules=none',
                  before, after, '--')
        fields = raw.split(b'\0')
        if not raw or fields.pop() or len(fields) % 2:
            return {}
        for header, name in zip(fields[::2], fields[1::2], strict=True):
            old, new, _, _, change = header.split()
            if (old, new, change) not in {(b':000000', b'100644', b'A'), (b':100644', b'100644', b'M')}:
                return {}
            path = name.decode('utf-8')
            match = MATERIAL.fullmatch(path)
            if not match or (root / path).resolve() in protected:
                return {}
            materials.setdefault(int(match[1]), set()).add(path)
    return materials


def select(root, event, event_file):
    try:
        payload = json.loads(Path(event_file).read_text(encoding='utf-8'))
        return changed_materials(root, event, payload)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, subprocess.CalledProcessError):
        print('Cannot prove the complete change is materials only. Running full regression.')
        return {}


def check(root, materials):
    # Use the existing static reader. Never enable trusted execution for a PR.
    import lesson
    import quality
    from material_revision import notebook_index

    result = 0
    for week, names in sorted(materials.items()):
        scopes = {'review' if '/review/' in name else 'lesson' for name in names}
        scope = 'both' if len(scopes) == 2 else scopes.pop()
        for name in sorted(names):
            path = quality.safe_file(root, name)
            # Supplementary books and handouts may be outside the canonical pair.
            if name.endswith('.ipynb'):
                notebook_index(quality.load(path))
            elif not path.read_text(encoding='utf-8').strip():
                raise ValueError('Empty material: ' + name)
        result = max(result, lesson.main(['--root', str(root), '--week', str(week), '--scope', scope]))
    return result


def main():
    materials = select(ROOT, os.getenv('GITHUB_EVENT_NAME'), os.getenv('GITHUB_EVENT_PATH'))
    if not materials:
        print('Full course regression including private Docker.')
        return 0
    print('Static material checks for weeks', sorted(materials))
    status = check(ROOT, materials)
    if status == 0:
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            print('materials_only=true', file=output)
    return status


if __name__ == '__main__':
    raise SystemExit(main())
