#!/usr/bin/env python3
"""Inspect public implementation evidence without executing student submissions."""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import sys

import quality
from lesson_preservation import digest, source
from material_revision import notebook_index


def equal(a, b, tol):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) == type(b) and a == b
    if type(a) is int:
        # IDs, counts and discrete assignments stay exact even at large magnitudes.
        return type(b) in (int, float) and a == b
    if isinstance(a, float) and isinstance(b, (int, float)):
        return math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,abs_tol=tol,rel_tol=tol)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(equal(x,y,tol) for x,y in zip(a,b))
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(equal(a[k],b[k],tol) for k in a)
    return type(a) == type(b) and a == b


def compare_cases(interface, samples):
    """Compare full structured values, including ordering and identity. Distinct probes required."""
    tol = interface['tolerance']
    if type(tol) not in (int, float) or not 0 <= tol <= 1e-5:
        raise ValueError('Explicit bounded absolute and relative tolerance required')
    seen, covered, failures, expected = set(), set(), [], set()
    normal, boundary, changed = 'normal', 'boundary', 'changed'
    for s in samples:
        key = digest(s['input'])
        if key in seen:
            failures.append('repeated_case:' + key)
        seen.add(key)
        expected.add(digest(s['expected']))
        covered.add(s['kind'])
        for who in ('teacher', 'solver'):
            run = s[who]
            if not equal(s['expected'], run['actual'], tol) or run.get('unmodified') is not True:
                failures.append('wrong_result_or_mutation:' + who + ':' + key)
    if not {normal, boundary, changed} <= covered or len(expected) < 2:
        failures.append('insufficient_independent_cases')
    if interface.get('paired'):
        witnesses = set()
        for i, sample in enumerate(samples):
            if 'same_as' not in sample and 'differs_from' not in sample:
                continue
            for key, target in [('same_as', True), ('differs_from', False)]:
                if key not in sample:
                    continue
                j = sample[key]
                if type(j) is not int or not 0 <= j < i:
                    failures.append('invalid_pair:' + str(i))
                    continue
                for who in ('expected', 'teacher', 'solver'):
                    def result(item):
                        return item[who] if who == 'expected' else item[who]['actual']
                    if equal(result(samples[j]), result(sample), tol) != target:
                        failures.append('invalid_contrast:' + who + ':' + str(i))
                witnesses.add(key)
        if witnesses != {'same_as', 'differs_from'}:
            failures.append('missing_contrast')
    return failures


def substantive(cell):
    """Reject comments, unchanged placeholders and def-only no-ops in a Python response."""
    def nonempty(stmt):
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            return False
        if isinstance(stmt, ast.Return) and (
                stmt.value is None or isinstance(stmt.value, ast.Constant) and stmt.value.value is None):
            return False
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return any(map(nonempty, stmt.body))
        return not isinstance(stmt, (ast.Pass, ast.Import, ast.ImportFrom))
    try:
        return any(map(nonempty, ast.parse(source(cell)).body))
    except SyntaxError:
        return False


def inspect(root, plan, evidence_dir, index):
    failures, evidence = [], {}
    if index.get('plan_digest') != digest(plan):
        failures.append('stale_plan')
    if set(index['reports']) != set(plan['executions']) or not index['reports']:
        raise ValueError('Incomplete replay inventory')
    if set(index['tests']) != set(plan['functions']) or not index['tests']:
        raise ValueError('Incomplete function inventory')

    def record(ref):
        p = quality.safe_file(evidence_dir, ref['file'])
        h = quality.file_digest(p)
        if h != ref['sha256']:
            raise ValueError('Changed evidence: ' + ref['file'])
        evidence[ref['file']] = h
        return quality.load(p)

    books, solutions, instructors = {}, {}, {}
    if not any(role == 'teacher' for role in plan['executions'].values()):
        raise ValueError('Missing instructor replay')
    for name, required in plan['executions'].items():
        file = quality.safe_file(root, name)
        h = quality.file_digest(file)
        ref = index['reports'][name]
        if h != ref['source']:
            failures.append('stale_source:' + name)
        original_doc = quality.load(file)
        original = notebook_index(original_doc)
        books[name] = h
        code_ids = [k for k,c in original.items() if c['cell_type']=='code' and source(c).strip()]

        def executed(r, wanted, cells):
            run = record(r)
            return (run['sha256'] == wanted == run.get('after_sha') and run.get('result') == 'executed'
                    and list(run['cells']) == code_ids and all(v.get('ok') is True and
                    v.get('source_sha') == hashlib.sha256(''.join(cells[key]['source']).encode()).hexdigest()
                    for key, v in run['cells'].items()))

        if not executed(ref['original'], h, original):
            failures.append('original_incomplete:' + name)
        if required == 'teacher':
            instructors[name] = original
            continue
        actual = {k for k,c in original.items()
                  if 'response' in c.get('metadata',{}).get('tags',[]) and c['cell_type']=='code'}
        if not isinstance(required, list) or not actual or actual != set(required):
            raise ValueError('Every executable response must be covered: ' + name)
        completed_doc = record(ref['solved_book'])
        completed = notebook_index(completed_doc)
        solutions[name] = completed
        if dict(original_doc, cells=None) != dict(completed_doc, cells=None):
            failures.append('changed_book_metadata:' + name)
        if list(completed) != list(original):
            failures.append('alternate_route:' + name)
            continue
        for cid,c in original.items():
            other = completed[cid]
            if cid in required:
                if (not substantive(other) or source(other).strip()==source(c).strip()
                        or dict(other, source='') != dict(c, source='')):
                    failures.append('unfinished_or_changed_role:' + cid)
            elif ('response' in c.get('metadata',{}).get('tags',[]) and
                  c['cell_type'] == 'markdown' and
                  (not source(other).strip() or source(other).strip() == source(c).strip())):
                failures.append('unfinished_written_response:' + cid)
            elif dict(c, source=source(c)) != dict(other, source=source(other)):
                if ('response' not in c.get('metadata',{}).get('tags',[]) or c['cell_type'] != 'markdown'
                        or dict(c, source='') != dict(other, source='')):
                    failures.append('changed_setup_or_question:' + cid)
        if not executed(ref['solved_run'], ref['solved_book']['sha256'], completed):
            failures.append('solved_incomplete:' + name)
    totals = {}
    for label, spec in plan['functions'].items():
        subject = index['reports'][spec['student']]
        assignment = plan['executions'][spec['student']]
        if not isinstance(assignment,list) or spec['cell'] not in assignment or plan['executions'][spec['teacher']] != 'teacher':
            raise ValueError('Invalid implementation target: ' + label)
        def def_count(cell):
            try:
                nodes = ast.parse(source(cell)).body
            except SyntaxError:
                return 0
            return sum(isinstance(node, ast.FunctionDef) and node.name == label and
                       substantive({'source': ast.get_source_segment(source(cell), node)})
                       for node in nodes)
        if (not label.isidentifier() or def_count(solutions[spec['student']].get(spec['cell'], {'source': ''})) != 1
                or not any(def_count(c) for c in instructors[spec['teacher']].values() if c['cell_type'] == 'code')):
            failures.append('missing_implementation:' + label)
        d = record(index['tests'][label])
        if (d['student_sha256'] != subject['solved_book']['sha256'] or d['teacher_sha256'] != books[spec['teacher']]
                or d['interface'] != label or d['cell'] != spec['cell']):
            failures.append('stale_interface:' + label)
        failures.extend(label + ':' + s for s in compare_cases(spec, d['cases']))
        totals[label] = len(d['cases'])
    if plan.get('paired') and not all(x.get('paired') is True for x in plan['functions'].values()):
        failures.append('unpaired_interface')
    return {'status': 'blocked' if failures else 'consistent_recorded_implementations',
            'authority': 'advisory_only', 'blockers': failures, 'case_counts': totals,
            'binding': digest([plan,index,evidence,books,quality.file_digest(Path(__file__))]), 'source_books': books,
            'limitations': 'Read-only review of recorded checks. No independent authentication, security, held-out grading, learner achievement, pacing or release decision.'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, required=True)
    ap.add_argument('--plan', type=Path, required=True)
    ap.add_argument('--index', type=Path, required=True)
    args = ap.parse_args()
    try:
        result = inspect(args.root.resolve(), quality.load(args.plan),
                         args.index.resolve().parent, quality.load(args.index))
    except (ValueError, KeyError, TypeError, OSError, IndexError, AttributeError, OverflowError) as exc:
        result = {'status':'invalid', 'errors':[str(exc)]}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(result['status'] != 'consistent_recorded_implementations')


if __name__ == '__main__':
    sys.exit(main())
