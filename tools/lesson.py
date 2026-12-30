#!/usr/bin/env python3
"""Read a weekly teaching brief or check local materials. Nothing runs without --run-trusted."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from lesson_probes import published_checks
from material_revision import notebook_index
import quality
from review_bank import inspect_bank


def brief(root, week):
    """Read the decision and time ledger before looking at any manuscript."""
    baseline, contract, rows = quality.read_plan(root)
    if baseline['errors']:
        raise ValueError('Plan and contract disagree: ' + ', '.join(baseline['errors']))
    design = quality.load(quality.safe_file(root, 'curriculum/course-harness.json'))
    weeks = {w['week']: w for w in design['weeks']}
    if len(weeks) != len(design['weeks']) or set(weeks) != set(range(1, 11)):
        raise ValueError('Expected one design per week')
    w = weeks[week]
    info = {k: w[k] for k in ('decision', 'minimum', 'ceiling', 'transfer', 'interface', 'prerequisites')}
    info['sources'] = {key: design['sources'][key]['locator'] for key in w['sources']}
    info['student_plan'] = contract['baseline']['path'] + f'#week-{week}'
    info['assessment'] = rows[f'week-{week}']['cells'][3]
    info.update(week=week, budget=next(r for r in contract['weeks'] if r['week'] == week),
                later_uses=[n for n in weeks if week in weeks[n]['prerequisites']],
                competition_year=contract['competition_year'], syllabus_label=contract['syllabus_label'],
                scope='Pinned plan only. Current official alignment unverified. Reconcile sources before authoring.')
    info['evidence_to_collect'] = [
        'A definition with units and assumptions, derivation, worked values and a valid counterexample.',
        'A student-only solution before consulting the key. Preserve the decision and independent coding.',
        'For code, execute completed copies and compare full outputs on changed and boundary inputs.',
        'Account for preparation once and separate teacher demonstration, independent work and retries.',
        'Keep duration estimates private. Inspect source and exports. Verify comprehension separately.']
    return info


def _paths(root, week, scope):
    folder = Path(f'lessons/week{week:02}')
    base = (root / folder).resolve()
    if not base.is_relative_to(root):
        raise ValueError('Week folder outside root')
    selection = []
    if scope != 'review':
        selection = [str(folder / p.name) for p in sorted(base.glob('*.ipynb'))]
    if scope != 'lesson':
        selection += [str(folder / 'review' / f'week{week:02}_review{suffix}.ipynb')
                      for suffix in ('', '_teacher')]
    return selection


def _check_lesson(root, week, books, blockers, warnings):
    questions = {False: [], True: []}
    solutions, responses = set(), {}
    numbered = {False: {}, True: {}}
    if not any(not name.endswith('_teacher.ipynb') for name in books):
        blockers.append('No student lesson notebook found')
        return {}
    for name, cells in books.items():
        teacher = name.endswith('_teacher.ipynb')
        required = {'solution'} if teacher else {'response'}
        if teacher and any('feedback' in c['metadata'].get('tags', []) for c in cells.values()):
            required.add('feedback')
        pending, prompt = None, None
        seen = set()

        def close_question():
            if pending and required - seen:
                blockers.append(pending + ' missing ' + ', '.join(sorted(required - seen)))
        for cid, cell in cells.items():
            ref = f'{name}#{cid}'
            tags = cell['metadata'].get('tags', [])
            if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
                raise ValueError('Invalid tags at ' + ref)
            body = ''.join(cell['source']).strip()
            tags = {t.strip().lower() for t in tags}
            if tags & {'feedback', 'solution'} and not body:
                blockers.append(ref + ' contains empty feedback or solution')
            if not teacher and 'solution' in tags:
                blockers.append(ref + ' discloses a tagged solution')
            if any(out.get('output_type') == 'error' for out in cell.get('outputs', [])):
                blockers.append(ref + ' contains saved errors')
            if 'question' in tags:
                close_question()
                pending, seen = ref, set()
                prompt = re.sub(r'^#{1,6}\s+', '', body)
                if not prompt:
                    blockers.append(ref + ' has an empty prompt')
                questions[teacher].append(prompt)
                # The published two-part class/study edition explicitly pairs
                # qNN with taskNN, regardless of the order of the books.
                match = re.fullmatch(r'task(\d+)' if teacher else r'q(\d+)', cid)
                if match:
                    numbered[teacher][match[1]] = prompt
            if teacher and 'solution' in tags:
                solutions.add((prompt, body))
            if not teacher and 'response' in tags:
                responses[ref] = (prompt, body)
                if cell.get('outputs') or cell.get('execution_count') is not None:
                    blockers.append(ref + ' contains a saved student response or result')
            if 'question' not in tags:
                seen.update(tags & required)
        close_question()
    if questions[True] and Counter(questions[True]) != Counter(questions[False]):
        blockers.append('Student and teacher question text differs. Compare the paired prompts.')
    for number in sorted(numbered[False].keys() & numbered[True].keys()):
        if numbered[False][number] != numbered[True][number]:
            blockers.append(f'q{number} does not match its teacher prompt task{number}')
    if not questions[False]:
        warnings.append('This edition does not mark question cells. Inspect untagged assignments separately.')
    if not questions[True]:
        warnings.append('No mirrored teacher prompts. Read the separate key or guide independently.')
    for ref, pair in responses.items():
        if pair[0] and pair[1] and pair in solutions:
            blockers.append(ref + ' reproduces a teacher solution')
    checks = published_checks(root, week, books)
    for check in checks:
        blockers.extend(check['anchor'] + ': ' + reason for reason in check['errors'])
    return {'tagged_questions': len(questions[False]), 'tagged_responses': len(responses), 'probes': checks}


def _delta(root, prior, week, scope):
    """Name affected cells for independent re-solving, without declaring changed prose wrong."""
    def indexed(base):
        result = {}
        for name in _paths(base, week, scope):
            if not (base / name).exists():
                continue
            cells = notebook_index(quality.load(quality.safe_file(base, name)))
            result[name] = {k: quality.digest({**cell, 'source': ''.join(cell['source'])})
                            for k, cell in cells.items()}
        if scope != 'review':
            folder = base / f'lessons/week{week:02}'
            for guide in sorted(folder.glob('*teacher*')):
                if guide.suffix in ('.md', '.txt', '.markdown'):
                    name = str(guide.relative_to(base))
                    result[name] = {'guide': quality.file_digest(quality.safe_file(base, name))}
        return result

    old, new = indexed(prior), indexed(root)
    if not old:
        raise ValueError('No earlier notebooks in the selected scope')
    changes = {}
    for name in sorted(old.keys() | new.keys()):
        before, after = old.get(name, {}), new.get(name, {})
        moved = [k for k in before if k in after] != [k for k in after if k in before]
        touched = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if touched or moved:
            changes[name] = {'cells': touched, 'relative_order_changed': moved}
    return changes


def inspect_week(root, week, scope='auto', *, against=None, run_trusted=False,
                 preservation_plan=None, preservation_review=None, implementation_index=None):
    if scope not in ('auto', 'lesson', 'review', 'both') or type(week) is not int or not 1 <= week <= 10:
        raise ValueError('Expected a valid week and scope')
    root = Path(root).resolve(strict=True)
    goals = brief(root, week)
    if scope == 'auto':
        folder = f'lessons/week{week:02}/review'
        scope = 'both' if (root / folder).is_dir() or (against and (Path(against) / folder).is_dir()) else 'lesson'
    blockers, warnings = [], []
    result = {'authority': 'advisory_only', 'week': week, 'scope': scope, 'brief': goals,
              'blockers': blockers, 'warnings': warnings, 'execution': {'status': 'not_run'},
              'limits': 'Check reasoning and sources independently. No private acceptance, learning or release claim.'}
    names = _paths(root, week, scope)
    core = [n for n in names if '/review/' not in n]
    books = {}
    if scope != 'review':
        books = {n: notebook_index(quality.load(quality.safe_file(root, n))) for n in core}
        result['lesson'] = _check_lesson(root, week, books, blockers, warnings)
    pending = False
    if scope != 'lesson':
        bank = inspect_bank(root, week, lesson_books=books if scope == 'both' else None)
        blockers.extend(bank['blockers'])
        warnings.extend(bank['warnings'])
        result['review'] = {'status': bank['status'], 'counts': bank['counts']}
        if bank['support']:
            result['review']['support'] = bank['support']
        pending = bank['status'] == 'review_required'
    if against is not None:
        result['review_changes'] = _delta(root, Path(against).resolve(strict=True), week, scope)
    if scope != 'review':
        # Ordinary read-only checks never present structural parity as a verified implementation.
        from lesson_preservation import TIME, TITLE, QUESTION
        indicators = {'coding_responses': [], 'time_labels': [], 'concept_headings_to_read': []}
        for name, cells in books.items():
            for key, cell in cells.items():
                loc = name + '#' + key
                tags = cell.get('metadata', {}).get('tags', [])
                body = ''.join(cell['source'])
                if TIME.search(body) or TIME.search(json.dumps(cell.get('metadata', {}), ensure_ascii=False)):
                    indicators['time_labels'].append(loc)
                if cell['cell_type']=='markdown' and 'question' not in tags and any(
                        QUESTION.search(t.strip().strip('*')) for t in TITLE.findall(body)):
                    indicators['concept_headings_to_read'].append(loc)
                if 'response' in tags and cell['cell_type']=='code' and not name.endswith('_teacher.ipynb'):
                    indicators['coding_responses'].append(loc)
        result['lesson']['revision_signals'] = indicators
        if indicators['time_labels']:
            warnings.append('Inspect possible duration labels. Keep teaching estimates in the private ledger.')
        if indicators['concept_headings_to_read']:
            warnings.append('Review question-style concept headings against the mathematical subject.')
        if not preservation_plan and result.get('review_changes'):
            warnings.append('Revision evidence missing. Read changed cells against the prior required route.')
        if indicators['coding_responses'] and implementation_index is None:
            result['implementation'] = {'status': 'not_checked', 'authority': 'advisory_only'}
    if implementation_index is not None and not (preservation_plan or {}).get('implementation'):
        raise ValueError('An implementation record requires a preservation plan with interfaces')
    if preservation_review is not None and preservation_plan is None:
        raise ValueError('A preservation review requires its plan')
    if preservation_plan is not None:
        if against is None or scope != 'lesson':
            raise ValueError('Preservation compares an explicit lesson scope against a prior root')
        from lesson_preservation import inspect
        record = inspect(root, against, week, preservation_plan, preservation_review)
        result['preservation'] = record
        blockers.extend(record['blockers'])
        pending |= record['status'] == 'review_required'
        implementation = preservation_plan.get('implementation')
        if implementation:
            if set(implementation['executions']) != set(core):
                blockers.append('implementation_book_inventory_mismatch')
            elif implementation_index is None:
                result['implementation'] = {'status': 'missing_implementation_record'}
                pending = True
            else:
                import lesson_implementation
                path = Path(implementation_index).resolve(strict=True)
                code_record = lesson_implementation.inspect(root, implementation, path.parent, quality.load(path))
                result['implementation'] = code_record
                blockers.extend(code_record['blockers'])
    if run_trusted and not blockers:
        from lesson_rehearsal import rehearse
        result['execution'] = rehearse(root, names)
        if result['execution']['status'] != 'executed':
            blockers.extend(result['execution']['blockers'] or ['Trusted rehearsal incomplete'])
    result['status'] = 'blocked' if blockers else 'review_required' if pending or result.get('review_changes') else 'consistent'
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=quality.ROOT)
    parser.add_argument('--week', type=int, required=True, choices=range(1, 11))
    parser.add_argument('--scope', choices=('auto', 'lesson', 'review', 'both'), default='auto')
    parser.add_argument('--against', type=Path, help='Compare notebook cells to a prior local checkout')
    parser.add_argument('--preservation-plan', type=Path,
                        help='Require assigned content and independent starters from a prior edition')
    parser.add_argument('--preservation-review', type=Path, help='Inspect the separate, bound reader record')
    parser.add_argument('--implementation-index', type=Path, help='Inspect recorded student and instructor runs and changed inputs')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plan', action='store_true', help='Print only the weekly brief')
    mode.add_argument('--run-trusted', action='store_true',
                      help='Run reviewed notebooks in fresh local processes. No security sandbox or private grading.')
    args = parser.parse_args(argv)
    if args.plan and (args.against or args.preservation_plan or args.preservation_review or args.implementation_index):
        parser.error('--plan does not inspect manuscripts')
    try:
        report = ({'status': 'plan_only', 'brief': brief(args.root.resolve(), args.week)} if args.plan
                  else inspect_week(args.root, args.week, args.scope, against=args.against, run_trusted=args.run_trusted,
                                    preservation_plan=quality.load(args.preservation_plan) if args.preservation_plan else None,
                                    preservation_review=quality.load(args.preservation_review) if args.preservation_review else None,
                                    implementation_index=args.implementation_index))
    except (ValueError, OSError, TypeError, KeyError, IndexError, AttributeError, SyntaxError,
            RuntimeError, StopIteration, OverflowError, ZeroDivisionError) as exc:
        report = {'status': 'invalid', 'errors': [str(exc)]}
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 2 if report['status'] == 'invalid' else 0 if report['status'] in ('plan_only', 'consistent') else 1


if __name__ == '__main__':
    raise SystemExit(main())
