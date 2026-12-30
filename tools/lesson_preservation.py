"""Read-only audit for lossless weekly revisions. No execution or release authority."""
from collections import Counter
import ast
import hashlib
import json
from pathlib import Path
import re

from material_revision import notebook_index
import quality

TIME = re.compile(
    r'(?:권장|예상|소요|학습|수업|자습|실습)\s*시간\s*(?:[：:＝=]|\d|약|내외|배정)|'
    r'\d\s*(?:시간\s*\d+\s*분|분\s*(?:수업|소요|이내|내외|권장|예상))|'
    r'(?:수업|강의|자습|실습|학습|권장|소요|예상|배정|풀이)[^\n\d]{0,10}\d+(?:\s*[-–~]\s*\d+)?\s*(?:분(?!류|할|모|자|의|산|해|포|리|야|석|기|수|위)|시간)|'
    r'(?<!\w)(?:study|class|practice|homework|estimated|reading)[ _-]*(?:time|minutes|duration)\b|'
    r'(?:^|\n)\s*#{1,6}[^\n]*\d+\s*(?:분(?!류|할|의|산|해|포|리|야|석|기|수|위)|시간|min(?:utes)?\b)', re.I)
TITLE = re.compile(r'(?m)^#{1,6}\s+([^\n]+)')
QUESTION = re.compile(r'(?:[?？]|(?:할|일|될|을|볼|는|질|를)까(?:요)?)\s*$')
FENCE = re.compile(r'(?ms)^\s*(?:```|~~~)(?:py(?:thon)?)?[ \t]*\n(.*?)^\s*(?:```|~~~)')
AXES = ('theory', 'independent_coding', 'wording', 'workload', 'assessment')


def digest(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                     separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def source(cell):
    return ''.join(cell['source']).replace('\r\n', '\n')


def dropped(before, after):
    """Require all nonblank old lines in order after specific substitutions."""
    remaining = iter(line.rstrip() for line in after.splitlines())
    return any(old.rstrip() not in remaining for old in before.splitlines() if old.strip())


def check_review(review, author, binding, changed):
    reasons = []
    if not isinstance(review, dict) or review.get('binding') != binding:
        return ['missing_or_stale_review']
    reader = review.get('reviewer')
    if not isinstance(reader, str) or not reader.strip() or reader.strip().casefold() == author.strip().casefold():
        reasons.append('separate_review_required')
    if review.get('decision') != 'retain':
        reasons.append('reviewer_requested_changes')
    for dim in AXES:
        item = review.get('checks', {}).get(dim, {})
        if (item.get('decision') != 'met' or not item.get('evidence', '').strip()
                or not item.get('counterexample', '').strip()):
            reasons.append('unreviewed:' + dim)
    reviewed = review.get('edits', {})
    if not isinstance(reviewed, dict) or set(reviewed) != set(changed):
        reasons.append('incomplete_changed_cell_review')
    elif any(not isinstance(v, str) or not v.strip() for v in reviewed.values()):
        reasons.append('empty_changed_cell_review')
    return reasons


def definitions(text):
    try:
        return {n.name for n in ast.walk(ast.parse(text)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    except SyntaxError:
        return set()


def reduce_starter(prior):
    """Derive the *only* allowed de-scaffolded version. No arbitrary replacement text."""
    old = source(prior)
    if prior['cell_type'] == 'markdown':
        label = re.match(r'\A\*\*[^*\n]+\*\*', old)
        return label.group() if label else old
    if prior['cell_type'] != 'code':
        return old
    try:
        mod = ast.parse(old)
    except SyntaxError:
        return old
    # Remove only pure comment lines and unused all-zero output forms. The
    # parsed program must still match the independently shortened syntax tree.
    def empty(node):
        if isinstance(node, ast.Dict):
            return all(isinstance(k, ast.Constant) and isinstance(k.value, str)
                       for k in node.keys) and all(map(empty, node.values))
        if isinstance(node, ast.List):
            return all(map(empty, node.elts))
        return isinstance(node, ast.Constant) and type(node.value) in (int, float) and node.value == 0
    ignore = set()
    for fn in mod.body:
        if not isinstance(fn, ast.FunctionDef) or len(fn.body) != 2:
            continue
        a, b = fn.body
        if (isinstance(a, ast.Assign) and len(a.targets) == 1 and isinstance(a.targets[0], ast.Name)
                and isinstance(a.value, ast.Dict) and empty(a.value)
                and isinstance(b, ast.Return) and isinstance(b.value, ast.Constant)
                and b.value.value is None and a.end_lineno < b.lineno):
            ignore.update(range(a.lineno, a.end_lineno + 1))
            fn.body.remove(a)
    new = '\n'.join(line for i, line in enumerate(old.splitlines(), 1)
                    if i not in ignore and not line.lstrip().startswith('#')).strip('\n') or '# 풀이'
    try:
        return new if ast.dump(ast.parse(new)) == ast.dump(mod) else old
    except SyntaxError:
        return old


def inspect(root, baseline, week, plan, review=None):
    root, baseline = Path(root).resolve(), Path(baseline).resolve()
    if root == baseline or plan.get('version') != 1 or plan.get('week') != week:
        raise ValueError('Expected a separate prior checkout and matching version 1 plan')
    author = plan.get('author')
    if not isinstance(author, str) or not author.strip():
        raise ValueError('A named editor is required')
    folder = Path('lessons') / f'week{week:02}'

    def names(base):
        return {p.name for p in (base / folder).glob('*.ipynb')}

    original, actual = names(baseline), names(root)
    if not original or set(plan['baseline']) != original:
        raise ValueError('Plan omits or changes a baseline book')
    problems, changes, required, current = [], {}, set(), {}
    substitutions = plan.get('substitutions', {})
    used, protected = set(), set()
    reduce = plan.get('remove_hints', {})
    reduced = set()
    student_order, role_names, additions = {}, set(), {}

    def block(kind, where):
        problems.append(kind + ':' + where)

    for name in sorted(original ^ actual):
        block('wrong_primary_books', name)
    for name in sorted(original):
        path = str(folder / name)
        ref_file = quality.safe_file(baseline, path)
        if quality.file_digest(ref_file) != plan['baseline'][name]:
            raise ValueError('Baseline bytes differ from frozen plan: ' + name)
        before = notebook_index(quality.load(ref_file))
        teacher = name.endswith('_teacher.ipynb')
        if not teacher:
            required.update(name+'#'+cid for cid in before)
            for c in before.values():
                if c['cell_type']=='code' and 'response' in c.get('metadata',{}).get('tags',[]):
                    role_names.update(definitions(source(c)))
        if name not in actual:
            continue
        new_file = quality.safe_file(root, path)
        current[name] = quality.file_digest(new_file)
        doc = quality.load(new_file)
        after = notebook_index(doc)
        if not teacher:
            student_order[name] = list(after)
        if TIME.search(json.dumps(doc.get('metadata', {}), ensure_ascii=False)):
            block('lesson_time', name)
        if [k for k in after if k in before] != [k for k in before if k in after]:
            block('reordered_without_route_review', name)
        for cid in sorted(before.keys() - after.keys()):
            block('absent_required_cell', name+'#'+cid)
        for cid, cell in after.items():
            key = name+'#'+cid
            s = source(cell)
            meta = cell.get('metadata', {})
            tags = set(meta.get('tags', []))
            if not teacher:
                required.add(key)
            if TIME.search(s) or TIME.search(json.dumps(meta, ensure_ascii=False)):
                block('lesson_time', key)
            if not teacher and (tags & {'solution', 'feedback'} or cell.get('outputs')):
                block('answer_or_output_in_student', key)
            prior_verifier = (cid in before and 'verification' in tags and digest(cell) == digest(before[cid])
                              and not tags & {'question', 'response', 'reading'})
            if not teacher and not prior_verifier and (meta.get('jupyter', {}).get('source_hidden') or
                                tags & {'hide-cell', 'remove-cell', 'hide-input', 'remove-input'}):
                block('hidden_student_work', key)
            if cell.get('cell_type') == 'markdown' and plan.get('technical_headings'):
                for title in TITLE.findall(s):
                    if QUESTION.search(title.strip().strip('*')):
                        block('question_in_concept_heading', key)
            if not teacher and 'response' not in tags:
                def commands(code):
                    snippets = [code] if cell['cell_type']=='code' else FENCE.findall(code)
                    return set().union(*(definitions(x) for x in snippets))
                additions[key] = commands(s) - (commands(source(before[cid])) if cid in before else set())
            if cid not in before:
                changes[key] = 'addition'
                if cell['cell_type'] == 'code' and not teacher:
                    block('new_executable_student_helper', key)
                continue
            prior = before[cid]
            old = source(prior)
            prior_tags = set(prior.get('metadata', {}).get('tags', []))
            if prior['cell_type'] != cell['cell_type'] or prior_tags != tags:
                block('changed_role', key)
            if digest(prior.get('attachments', {})) != digest(cell.get('attachments', {})):
                block('changed_illustration', key)
            if not teacher and 'response' in prior_tags:
                protected.add(key)
            if key in protected and dict(prior, source=None) != dict(cell, source=None):
                block('changed_starter_metadata', key)
            if old == s:
                continue
            changes[key] = 'edit'
            if key in protected:
                note = reduce.get(key, {})
                prompt = note.get('question')
                if (note.get('before') == digest(old) and note.get('after') == digest(s)
                        and note.get('reason', '').strip() and s == reduce_starter(prior)
                        and prompt in before and prompt in after and 'question' in
                        after[prompt].get('metadata', {}).get('tags', [])
                        and list(after).index(prompt) < list(after).index(cid)):
                    reduced.add(key)
                    changes[key] = 'removed_hint'
                else:
                    block('changed_starter', key)
                continue
            expected = old
            for sub in substitutions.get(key, []):
                a, b = sub['before'], sub['after']
                if (not a.strip() or not b.strip() or expected.count(a) != 1
                        or not sub.get('reason', '').strip() or a == b):
                    raise ValueError('Invalid substitution in ' + key)
                expected = expected.replace(a, b, 1)
                used.add(key)
            if prior['cell_type'] == 'code' and not teacher:
                if s != expected:
                    block('changed_given_code', key)
            elif dropped(expected, s):
                block('unaccounted_removal', key)
    for key, functions in additions.items():
        for target in sorted(functions & role_names):
            block('prefilled_function', key + '#' + target)
    if set(substitutions) != used:
        block('unused_substitution', ','.join(sorted(set(substitutions)-used)))
    if set(reduce) != reduced:
        block('invalid_hint_removal', ','.join(sorted(set(reduce) - reduced)))
    if not required:
        raise ValueError('No primary student obligations')
    visits, stages, sequence = Counter(), Counter(), {}
    for section in plan['activities']:
        step = section['id']
        if not step or step in sequence or not section.get('observable', '').strip():
            raise ValueError('Unique activities with explicit student evidence required')
        if section['phase'] not in ('class', 'study') or section.get('required') is not True:
            block('not_compulsory', step)
        if not section['cells']:
            raise ValueError('Empty activity ' + step)
        sequence[step] = len(sequence)
        for dep in section['after']:
            if dep not in sequence or dep == step:
                block('predecessor_missing', step)
        for cid in section['cells']:
            visits[section['book']+'#'+cid] += 1
            stages[section['phase']] += 1
    for book, order in student_order.items():
        assigned = [c for section in plan['activities'] if section['book'] == book for c in section['cells']]
        if assigned != order:
            block('route_inverts_execution_or_reading_order', book)
    for key in sorted(required | visits.keys()):
        if key not in required or visits[key] != 1:
            block('unknown_or_unassigned_or_repeated', key)
    if plan.get('cover_companions'):
        # Bind all top-level files, including the student check module and offline handouts.
        actual_files = {p.name for p in (root / folder).iterdir() if p.is_file()}
        if actual_files != set(current) | set(plan.get('companions', [])):
            block('incomplete_companion_set', str(folder))
    for file in plan.get('companions', []):
        if Path(file).name != file or file in current or not file.strip():
            raise ValueError('Invalid or repeated companion')
        current[file] = quality.file_digest(quality.safe_file(root, str(folder/file)))
    binding = digest({'plan': plan, 'current': current,
                      'evaluator': quality.file_digest(Path(__file__))})
    pending = check_review(review, author, binding, changes)
    return {'status': 'blocked' if problems else 'review_required' if pending else 'review_recorded',
            'authority': 'advisory_only', 'binding': binding,
            'current': current, 'changes': changes, 'blockers': problems, 'pending': pending,
            'assigned': dict(stages), 'response_cells': len(protected), 'shortened_starters': len(reduced),
            'limits': 'Checks recorded roles and evidence only. Inspect meaning, rendering, implementation, actual effort and independent authorship separately. No approval or release.'}
