"""Check an existing review bank offline. No notebook code or external sources run.

A consistent result concerns the stored records only. It cannot attest to the
independence of a solver, correctness of an answer or quality of a retry.
"""
import ast
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import re

from discovery_loop import integer, strings, text
from lesson_contrasts import compare_cases, require, snapshot
from quality import digest


def _sha(source):
    return sha256(source.encode()).hexdigest()


def _index(book, week, role, blockers):
    """Keep notebook order. A manifest cannot silently skip or regroup a cell."""
    require(book.get('nbformat') == 4 and isinstance(book.get('cells'), list), f'Invalid {role} notebook')
    seen, groups = set(), {}
    for cell in book['cells']:
        ref = text(cell['id'], 'cell ID')
        require(ref not in seen, f'{role}: duplicate cell {ref}')
        seen.add(ref)
        raw = cell['source']
        src = ''.join(raw) if isinstance(raw, list) else raw
        require(isinstance(src, str) and cell['cell_type'] in ('code', 'markdown'), f'Invalid cell {ref}')
        tags = {t.strip().lower() for t in strings(cell['metadata'].get('tags', []), ref)}
        if role == 'student':
            if cell.get('execution_count') is not None:
                blockers.append(f'{ref}: saved student execution count')
            if cell.get('outputs'):
                blockers.append(f'{ref}: saved student output')
            if 'solution' in tags or ref.endswith(('-key', '-solution', '-feedback', '-method', '-retry', '-tutor')):
                blockers.append(f'{ref}: teacher material in student notebook')
        if any(out['output_type'] == 'error' for out in cell.get('outputs', [])):
            blockers.append(f'{ref}: saved error output')
        match = re.fullmatch(r'w(\d+)-(\d+)-(.+)', ref)
        if not match:
            require('question' not in tags and 'solution' not in tags, f'Unnumbered item cell {ref}')
            continue  # introductions and common imports
        number, suffix = int(match[2]), match[3]
        require(ref == f'w{week}-{number:02}-{suffix}', f'Wrong item identity: {ref}')
        if number in groups and number != next(reversed(groups)):
            blockers.append(f'{role}: split item at {ref}')
        groups.setdefault(number, {})[suffix] = src
        if suffix not in ('answer', 'work'):
            text(src, ref)
        if suffix in ('prompt', 'key', 'feedback', 'answer', 'retry') and cell['cell_type'] != 'markdown':
            blockers.append(f'{ref}: expected a markdown cell')
        if cell['cell_type'] == 'code':
            try:
                ast.parse(src)
            except SyntaxError:
                blockers.append(f'{ref}: invalid Python syntax')
        elif suffix in ('data', 'setup', 'solution', 'function', 'starter', 'helper', 'example') or suffix.startswith('run'):
            blockers.append(f'{ref}: expected a code cell')
    return groups


def _notebooks(root, week, manifest, legacy, blockers):
    files, books = manifest['files'], []
    receipts = manifest['validation'].get('notebooks', {})
    for role, suffix in [('student', ''), ('teacher', '_teacher')]:
        name = f'week{week:02}_review{suffix}.ipynb'
        path = f'lessons/week{week:02}/review/{name}'
        book, actual = snapshot(root, path)
        meta = files[role if legacy else name]
        locator, size = ('name', 'size_bytes') if legacy else ('path', 'bytes')
        if meta[locator] != (name if legacy else path) or meta[size] != (root / path).stat().st_size:
            blockers.append(f'{role}: incorrect notebook path or size')
        recorded = receipts.get('sha256', {}).get(name, receipts.get(role + '_sha256'))
        if actual != meta['sha256'] or (not legacy and manifest['schema_version'] == 1 and recorded != actual):
            blockers.append(f'{role}: stale notebook digest')
        cells = book['cells']
        if not legacy and (meta['contains_answers'] is not (role == 'teacher') or meta['cells'] != len(cells)
                           or meta['code_cells'] != sum(c['cell_type'] == 'code' for c in cells)):
            blockers.append(f'{role}: incorrect role or cell counts')
        books.append(_index(book, week, role, blockers))
        if role == 'student':
            student_cells = [''.join(c['source']).strip() for c in cells]
            student_text = '\n'.join(student_cells)
        else:
            for cell in cells:
                if cell['id'].endswith(('-key', '-feedback', '-answer', '-solution', '-retry', '-function')):
                    source = ''.join(cell['source']).strip()
                    if source in student_cells or ('\n' in source and source in student_text):
                        blockers.append(f"{cell['id']}: teacher content in student notebook")
    return books


def _check_sources(item, catalog, technical, legacy, rich):
    refs = [item['primary'], *item.get('supplement', [])] if legacy else item['sources']
    for ref in strings(refs, 'sources', nonempty=True):
        entry = catalog.get(ref)
        require(entry and entry.get('id', ref) == ref, f'unknown source {ref}')
        for key in ('title', 'url', 'locator'):
            text(entry.get(key), f'{ref} {key}')
    if rich:
        require(item['source_locators'] == {r: catalog[r]['locator'] for r in refs}, 'wrong source locators')
    for anchor in item.get('technical_anchors', []):
        if isinstance(technical, list):
            require(integer(anchor, 'technical anchor', 1) <= len(technical), 'unknown technical anchor')
        else:
            require(anchor in technical and anchor in refs, 'unlinked technical anchor')


def _coding(item, student, teacher, validation, prefix, legacy, rich):
    """Compare syntax trees, including example arguments across different display wrappers."""
    starter = student['work'] if legacy else student['function' if rich else 'starter']
    solution = teacher['function' if rich else 'solution']
    stub = ast.parse(starter).body
    require(len(stub) == 1 and isinstance(stub[0], ast.FunctionDef), 'expected one student stub')
    func = stub[0]
    require(len(func.body) == 1 and ast.unparse(func.body[0]) in ('pass', '...'), 'nonblank student stub')
    implementation = ast.parse(solution).body
    defs = [node for node in implementation if isinstance(node, ast.FunctionDef) and node.name == func.name]
    require(len(defs) == 1 and ast.dump(func.args) == ast.dump(defs[0].args), 'function signature mismatch')
    require(len(defs[0].body) > 1 or ast.unparse(defs[0].body[0]) not in ('pass', '...'), 'teacher stub')

    def calls(group):
        runs = [src for role, src in group.items() if role.startswith('run') or role == 'example']
        if legacy:
            runs = [re.sub(r'^# ?', '', src, flags=re.M) for src in runs]
        # The earliest paired prompts embed the teacher demonstration after the definition.
        tree = ast.parse('\n'.join(runs)) if runs else ast.Module(
            body=[node for node in implementation if not isinstance(node, ast.FunctionDef)], type_ignores=[])
        return [ast.dump(node) for node in ast.walk(tree) if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name) and node.func.id == func.name]

    require(any(k.startswith('run') or k == 'example' for k in student), 'missing student demonstration')
    examples = calls(student)
    require(examples and examples == calls(teacher), 'example call or argument mismatch')
    if legacy:
        records = [c for c in validation['cases'] if c['n'] == item['n']]
        require(records and [c['name'] for c in records] == item['kernel_case_ids']
                and all(c['pass'] is True and c['actual'] == c['expected'] for c in records), 'kernel case mismatch')
    elif rich:
        run = item['execution']
        signature = ast.parse(item['signature'] + '\n    pass').body
        require(len(signature) == 1 and isinstance(signature[0], ast.FunctionDef)
                and signature[0].name == func.name and ast.dump(signature[0].args) == ast.dump(func.args),
                'stale signature record')
        expected = {prefix + k: _sha(v) for k, v in student.items() if k != 'work'}
        require(run['student_cell_source_sha256'] == expected and run['cell'] == prefix + 'function'
                and run['function_name'] == func.name and run['cell_source_sha256'] == _sha(solution),
                'stale execution references')
        require(run['actual_passed'] is True and integer(run['checked'], 'checked', 1) == run['matched']
                and run['nonmutation'] is True and run['signature_exact'] is True, 'execution mismatch')
    elif 'function_check' in item:
        n = str(item['n'])
        check = validation['functions']['cases'][n]
        code = '\n'.join(solution.splitlines()[:defs[0].end_lineno])
        require(item['function_check'] == 'validation.functions.cases.' + n and check['total'] > 0
                and _sha(code) == check['function_sha256'], 'wrong function check')
    else:
        check = item['executable_evidence']
        require(check['function'] == func.name and check['cases'] > 0
                and check['teacher_function_sha256'] == _sha(solution), 'stale function evidence')


def _rich_evidence(item, prefix):
    n, check, retry = item['n'], item['answer_check'], item['changed_case']
    first = check['first_pass']
    require(first['id'] == n and first['first_pass'] == item['expected'] and check['matched'] is True
            and check['solution_judgment'] == 'pass', 'first-pass answer mismatch')
    text(first['evidence'], 'first-pass evidence')
    require(retry['id'] == n and 'answer' in retry and check['retry_matched'] is True, 'retry mismatch')
    text(retry['evidence'], 'retry evidence')
    text(item['retry_check'], 'retry check')
    require(item['scoring']['locator'] == item['feedback_link'] == 'key/' + prefix + 'feedback',
            'wrong feedback locator')
    text(item['feedback_review'], 'feedback review')
    require({f'decision{n}', f'feedback{n}'} <= set(check['contrast_criteria']), 'wrong review criteria')
    require(compare_cases(item['counterexamples'], 'decision'), 'shortcut matches every case')
    inv = item['invariance']
    case = dict(id=inv['change'], sound=inv['original'], wrong=inv['transformed'])
    require(not compare_cases([case], 'invariance'), 'invariance mismatch')
    if item['kind'] == 'selected':
        choices = first['choices']
        correct = [c['choice'] for c in choices if c['correct'] is True]
        require(correct == [item['single_answer_index']] == [item['expected']]
                and [c['choice'] for c in choices] == list(range(1, len(choices) + 1)), 'choice mismatch')


def _item(item, student, teacher, validation, prefix, legacy, rich):
    n, kind = item['n'], item['kind']
    prompt = student['prompt']
    title, _, body = prompt.partition('\n')
    require(re.fullmatch(rf'##\s+0*{n}\.\s+\S.*', title) and body.strip(), 'missing or wrong prompt heading/body')
    require(('work' if legacy or rich else 'answer') in student, 'missing student response space')
    require(item.get('expected') is not None, 'missing expected result')
    shared = {'data', 'setup', 'helper', 'help'}
    if rich:
        shared.add('run')
    if kind == 'code':
        require({'data', 'setup'} & student.keys(), 'missing example data')
        _coding(item, student, teacher, validation, prefix, legacy, rich)
    else:
        require(not {'function', 'starter', 'solution'} & (student.keys() | teacher.keys()), 'wrong item kind')
    require(all(student.get(k) == teacher.get(k) for k in shared), 'shared data or helper mismatch')
    if legacy:
        require(teacher['answer'].partition('\n')[0] == title, 'teacher heading mismatch')
        text(teacher['retry'], 'teacher retry')
        text(item['demand'], 'decision')
        text(item['retry'], 'retry')
        require(all(item[k] == 'accepted' for k in ('source_verdict', 'blind_verdict', 'status')),
                'unresolved review')
        return

    require(prompt == teacher['prompt'], 'student and teacher prompt mismatch')
    require(next(iter(student)) == next(iter(teacher)) == 'prompt', 'prompt must precede work and feedback')
    refs = item['cells']
    require({'key', 'feedback'} <= teacher.keys() and refs['worked_answer'] == prefix + 'key'
            and refs['feedback'] == prefix + 'feedback',
            'wrong answer or feedback cell')
    if 'solution' in refs:
        require(refs['solution'] == prefix + 'solution' and 'solution' in teacher, 'wrong solution cell')
    for role, group in [('student', student), ('teacher', teacher)]:
        pairs = [(prefix + suffix, src) for suffix, src in group.items()]
        require(refs[role] == [key for key, _ in pairs], f'{role} cell references or order')
        hashes = {key: _sha(src) for key, src in pairs} if rich else digest(pairs)
        require(item[role + '_source_sha256'] == hashes, f'{role} cell digest mismatch')
    for key in ('decision', 'wrong_approach', 'adaptation'):
        text(item[key], key)
    if kind == 'selected':
        index = integer(item['single_answer_index'], 'choice', 1)
        options = re.findall(r'(?m)^\|?\s*([①-⑳])', prompt)
        key = re.search(r'[①-⑳]', teacher['key'])
        if options and key:
            require(index <= len(options) and options[index - 1] == key[0], 'choice mismatch')
        if rich and options:
            require(len(options) == len(item['answer_check']['first_pass']['choices']), 'unreviewed choice')
    if rich:
        _rich_evidence(item, prefix)
    else:
        text(item['changed_case'], 'retry')
        if kind != 'code' or 'function_check' not in item:
            check = item['answer_check']
            require(check['status'] == 'checked' and 'observed' in check and 'changed_case' in check,
                    'unchecked answer or retry')
            if kind == 'selected' and isinstance(check['observed'], dict):
                require(check['observed']['option'] == index, 'recorded choice mismatch')
            if 'student_prompt_sha256' in check or 'answer_and_feedback_sha256' in check:
                require(check['student_prompt_sha256'] == _sha(prompt)
                        and check['answer_and_feedback_sha256'] == _sha(teacher['key'] + '\n' + teacher['feedback']),
                        'stale answer check')


def _lesson_links(root, week, manifest, books, blockers, warnings):
    """Follow the bank's declared support and duplicate comparisons into the student route."""
    from material_revision import notebook_index
    base, rows = manifest.get('baseline', {}), manifest['items']
    names, sep = base.get('lesson_keys'), ':'
    if week == 1 and 'week1' in rows[0]:
        names = {'W': 'lessons/week01/reference/week01_theory_reference.ipynb'}
    elif week == 4 and 'protected' in base:
        names, sep = {'main': 'lessons/week04/week04_classification.ipynb',
                      'study': 'lessons/week04/week04_model_selection.ipynb',
                      'teacher': 'lessons/week04/week04_teacher.ipynb'}, '/'
    if not names:
        warnings.append('No published mapping between the bank and its lesson cells. Check support separately.')
        return {'status': 'unmapped'}
    loaded = dict(books)
    anchors, earlier = {}, {}
    for alias, path in names.items():
        if path not in loaded:
            loaded[path] = notebook_index(snapshot(root, path)[0])
        for key, cell in loaded[path].items():
            anchors[alias + sep + key] = cell
    for path, sha in base.get('earlier_banks', {}).items():
        previous, digest = snapshot(root, path)
        for key in notebook_index(previous):
            if key.endswith('-prompt'):
                require(key not in earlier, f'Ambiguous earlier task {key}')
                earlier[key] = (path, digest == sha)
    pins = base.get('lesson_cells', {})
    affected, used, comparisons = defaultdict(set), set(), {}
    start = len(blockers)

    def check(refs, ids, label, student=True):
        for ref in strings(refs, label, nonempty=True):
            cell = anchors.get(ref)
            if cell is None or (student and ref.startswith('teacher/')):
                blockers.append(f'{label}: missing student support or wrong role at {ref}')
                continue
            if pins:
                pin = pins.get(ref)
                if not pin:
                    blockers.append(f'{label}: unbound lesson cell {ref}')
                elif (pin['cell_type'] != cell['cell_type'] or
                      pin['source_sha256'] != _sha(''.join(cell['source']))):
                    affected[ref].update(ids)
            used.add(ref)

    numbers = {item['n'] for item in rows}
    for task in manifest.get('existing_task_crosswalk', []):
        source, ids = integer(task['existing_task'], 'existing task', 1), task['items']
        require(source not in comparisons and ids and len(ids) == len(set(ids)) and set(ids) <= numbers,
                f'Existing task {source}: ambiguous or missing review items')
        comparisons[source] = ids
        check(task['anchors'], ids, f'Existing task {source}', student=False)
        text(task['reason'], 'comparison reason')
    for item in rows:
        n = item['n']
        if 'week1' in item:
            check(['W:' + key for key in item['week1']], [n], f'Item {n}')
            continue
        roles = ('prerequisite_cell', 'explanation', 'practice')
        for role in roles + (('return_to',) if sep == '/' else ()):
            refs = item[role]
            check([refs] if isinstance(refs, str) else refs, [n], f'Item {n} {role}')
        if sep == '/':
            pair = item['closest_tasks']
            if (pair['n'] != n or n not in comparisons.get(pair['core'], ())
                    or pair['within_bank'] == n or pair['within_bank'] not in numbers
                    or pair['prior'] not in earlier):
                blockers.append(f'Item {n}: broken comparison with a lesson, previous bank or peer')
            elif not earlier[pair['prior']][1]:
                affected[earlier[pair['prior']][0]].add(n)
            text(pair['distinct_decision'], f'Item {n} distinction')
            text(item['new_reasoning'], f'Item {n} reasoning')
    changes = {k: sorted(v) for k, v in sorted(affected.items())}
    return {'status': 'blocked' if len(blockers) > start else 'review_required' if changes else 'linked',
            'unique_anchors': len(used), 'compared_tasks': len(comparisons), 'affected_items': changes}


def inspect_bank(root: Path, week: int, *, lesson_books=None) -> dict:
    """Read the named bank and optionally trace its links into the lesson books."""
    blockers, warnings, counts, support = [], [], {}, {}
    try:
        integer(week, 'week', 1)
        manifest, _ = snapshot(root, f'lessons/week{week:02}/review/review_manifest.json')
        version = integer(manifest['schema_version'], 'schema_version', 1)
        require(version in (1, 2), 'Unsupported review manifest format')
        rich = version == 2
        legacy = not rich and manifest['files'].keys() == {'student', 'teacher'}
        require(len(manifest['files']) == 2, 'Expected one student and one teacher file record')
        validation = manifest['validation']
        require(isinstance(validation, dict) and validation, 'Missing validation records')
        student, teacher = _notebooks(root, week, manifest, legacy, blockers)
        items = manifest['items']
        numbers = [integer(i['n'], 'item number', 1) for i in items]
        kinds = Counter(i['kind'] for i in items)
        counts = dict(items=len(items), **{k: kinds[k] for k in ('selected', 'written', 'code')})
        if not numbers or numbers != list(student) or numbers != list(teacher):
            blockers.append('Item numbers or order differ across manifest and notebooks')
        if (integer(manifest['question_count'], 'question count', 1) != len(items)
                or kinds != Counter(manifest['kind_counts'])
                or kinds.keys() - {'selected', 'written', 'code'}):
            blockers.append('Question count or kind counts disagree')
        if legacy:
            warnings.append('Legacy teacher answers share headings only. Full prompt parity cannot be checked.')
        else:
            coverage = defaultdict(list)
            for item in items:
                coverage[item['area']].append(item['n'])
            if dict(coverage) != {name: entry['items'] for name, entry in manifest['coverage'].items()}:
                blockers.append('Area coverage disagrees with items')
        if rich:
            bank = validation['bank']
            run = bank['execution']
            if (manifest.get('review', {}).get('direct_counts', {}).get('open_defects')
                    or bank['status'] not in ('passed_local', 'passed') or bank['no_unresolved_item_defects'] is not True
                    or bank['fresh_solver_and_retry'] is not True or run['status'] != 'passed'
                    or run['matched_prompts'] != len(items) or run['matched_signatures'] != kinds['code']
                    or run['blank_stubs'] != kinds['code']):
                blockers.append('Unresolved review or inconsistent execution records')
        elif not legacy:
            checks = validation.get('functions', {})
            if (not validation.get('notebooks') or checks.get('failed_current_cases') or checks.get('input_mutations')
                    or validation.get('all_items', {}).get('unresolved_material_issues_in_scope')):
                blockers.append('Unresolved review or missing notebook checks')
        technical = manifest.get('technical_references', {})
        catalog = dict(manifest['sources'])
        if isinstance(technical, dict):
            catalog.update(technical)
        for item in items:
            n = item['n']
            prefix = f'w{week}-{n:02}-'
            try:
                _check_sources(item, catalog, technical, legacy, rich)
                _item(item, student[n], teacher[n], validation, prefix, legacy, rich)
            except (KeyError, ValueError, SyntaxError) as exc:
                blockers.append(f'Item {n}: {exc}')
        if lesson_books is not None and items:
            support = _lesson_links(root, week, manifest, lesson_books, blockers, warnings)
        status = ('blocked' if blockers else 'review_required' if support.get('affected_items') else 'consistent')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        blockers.append(f'Invalid review bank: {exc}')
        status = 'invalid'
    return dict(status=status, blockers=blockers, warnings=warnings, counts=counts, support=support)
