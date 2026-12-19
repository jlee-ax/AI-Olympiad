#!/usr/bin/env python3
"""Compare frozen requirements and recorded judgments with local notebook bytes.

Run after substantive review. No cells run here. Case outcomes are the reviewer's
recorded labels or decisions, compared exactly. Use "distinguish" for a wrong
method that must be exposed and "invariant" for an intentionally equal result.
A "review" criterion has no machine-comparable cases. See test_lesson_contrasts.py
for a synthetic pair of inputs. The caller preserves the original requirements.
"""
import argparse
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

from discovery_loop import local_file, pairs, strings, text
from graph_paths import mirrored_items
from quality import clean_json


TAGS = {'student': 'question', 'solution': 'solution'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, keys, where):
    require(isinstance(obj, dict) and obj.keys() == set(keys.split()),
            f'{where} requires exactly these fields: {keys}')


def decimal_value(token):
    # Reject overflows as in quality.py, without rounding close decisions to a tie.
    clean_json(float(token))
    try:
        return Decimal(token)
    except InvalidOperation as exc:
        raise ValueError('Invalid decimal exponent') from exc


def snapshot(root, name):
    """Hash and parse the same bytes, including for the external requirements."""
    raw = local_file(root, name).read_bytes()
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_float=decimal_value)
    clean_json(value)
    require(isinstance(value, dict), f'Expected an object in {name}')
    return value, sha256(raw).hexdigest()


def index_books(root, books):
    require(isinstance(books, dict) and books, 'Missing notebooks')
    hashes, sections = {}, {}
    cells = {role: set() for role in TAGS}
    tagged = {role: set() for role in TAGS}
    for alias, declaration in books.items():
        fields(declaration, 'path role', alias)
        role = declaration['role']
        require(re.fullmatch(r'[A-Za-z0-9_-]+', alias) and role in tuple(TAGS),
                f'Invalid notebook alias or role for {alias}')
        book, digest = snapshot(root, declaration['path'])
        require(digest not in hashes.values(), f'Duplicate notebook at {alias}')
        hashes[alias] = digest
        require(type(book.get('nbformat')) is int and book['nbformat'] == 4
                and isinstance(book.get('cells'), list) and book['cells'], f'Invalid notebook {alias}')
        sections[alias] = book['cells']
        for cell in book['cells']:
            require(isinstance(cell, dict) and isinstance(cell.get('id'), str)
                    and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', cell['id'])
                    and cell.get('cell_type') in ('markdown', 'code')
                    and isinstance(cell.get('metadata'), dict), f'Invalid cell in {alias}')
            ref = alias + '/' + cell['id']
            require(ref not in cells[role], f'Duplicate cell {ref}')
            source = cell.get('source')
            if isinstance(source, list) and all(isinstance(line, str) for line in source):
                source = ''.join(source)
            text(source, ref)
            tags = strings(cell['metadata'].get('tags', []), ref)
            require(role != 'student' or 'solution' not in tags, f'Solution in student book at {ref}')
            cells[role].add(ref)
            if TAGS[role] in tags:
                tagged[role].add(ref)
    require(all(cells.values()), 'Both student and solution notebooks are required')
    prompts, solutions = mirrored_items(sections)
    return (hashes, cells, tagged, {'/'.join(k): v for k, v in prompts.items()},
            {'/'.join(k): v for k, v in solutions.items()})


def outcome_type(value):
    """Prevent different shapes, label types or empty outcomes creating a contrast."""
    if type(value) in (int, Decimal):
        return 'number'
    if type(value) is bool:
        return 'boolean'
    if isinstance(value, list) and value:
        return tuple(outcome_type(item) for item in value)
    require(isinstance(value, str) and value and value == value.strip(), 'Invalid case outcome')
    return 'label'


def compare_cases(cases, key):
    require(isinstance(cases, list) and cases, f'{key} requires case evidence')
    differences = {}
    for case in cases:
        fields(case, 'id sound wrong', key)
        name = text(case['id'], key)
        require(name == name.strip() and name not in differences, f'{key} invalid or duplicate case {name}')
        require(outcome_type(case['sound']) == outcome_type(case['wrong']),
                f'{key} incomparable outcomes in {name}')
        differences[name] = case['sound'] != case['wrong']
    return [name for name, changed in differences.items() if changed]


def inspect(root, requirements, review):
    plan, plan_hash = snapshot(root, requirements)
    record, review_hash = snapshot(root, review)
    fields(plan, 'week notebooks required', 'requirements')
    fields(record, 'author reviewer requirements_sha256 sha256 reviews', 'review')
    week = plan['week']
    require(type(week) is int and 1 <= week <= 10, 'Week must be an integer from 1 through 10')
    required, reviews = plan['required'], record['reviews']
    require(isinstance(required, dict) and required and isinstance(reviews, dict),
            'Expected nonempty requirements and a reviews object')
    hashes, cells, tagged, prompts, solutions = index_books(root, plan['notebooks'])
    blockers, findings = [], {}
    people = [unicodedata.normalize('NFKC', text(record[k], k)).strip().casefold()
              for k in ('author', 'reviewer')]
    if people[0] == people[1]:
        blockers.append('same_author_and_reviewer')
    if record['requirements_sha256'] != plan_hash:
        blockers.append('stale_requirements')
    recorded = record['sha256']
    require(isinstance(recorded, dict), 'Expected notebook hashes')
    for alias in sorted(hashes.keys() | recorded.keys()):
        if alias not in hashes or recorded.get(alias) != hashes[alias]:
            blockers.append(f'{alias}: missing, extra or stale notebook digest')
    for key in sorted(reviews.keys() - required.keys()):
        blockers.append(f'{key}: unexpected review')
    for key, rule in required.items():
        text(key, 'criterion ID')
        fields(rule, 'criterion mode', key)
        text(rule['criterion'], key)
        mode = rule['mode']
        require(mode in ('review', 'distinguish', 'invariant'), f'{key}: invalid mode')
        if key not in reviews:
            blockers.append(f'{key}: missing review')
            continue
        row = reviews[key]
        fields(row, 'student solution decision evidence' + ('' if mode == 'review' else ' cases'), key)
        text(row['evidence'], key + ' evidence')
        decision = row['decision']
        require(decision in ('pass', 'revise', 'uncertain'), f'{key}: invalid decision')
        if decision != 'pass':
            blockers.append(f'{key}: {decision}')
        for role, tag in TAGS.items():
            refs = set(strings(row[role], key + ' ' + role, nonempty=True))
            for ref in sorted(refs - cells[role]):
                blockers.append(f'{key}: unknown or wrong-role {role} cell {ref}')
            if tagged[role] and refs.isdisjoint(tagged[role]):
                blockers.append(f'{key}: missing {role} cell tagged {tag}')
        # Selective judgments may cite just one solution or discuss multiple prompts.
        selected = {prompts[ref] for ref in row['student'] if ref in prompts}
        for ref in row['solution']:
            if ref in solutions and solutions[ref] not in selected:
                blockers.append(f'{key}: {ref} belongs to a different tagged question')
        findings[key] = {'mode': mode, 'decision': decision}
        if mode != 'review':
            different = compare_cases(row['cases'], key)
            findings[key].update(case_count=len(row['cases']), different_cases=different)
            if mode == 'distinguish' and not different:
                blockers.append(f'{key}: wrong method matches every supplied case')
            if mode == 'invariant' and different:
                blockers.append(f'{key}: expected equal outcomes')
    return {'status': 'blocked' if blockers else 'consistent_recorded_evidence',
            'week': week, 'requirements_sha256': plan_hash, 'review_sha256': review_hash,
            'sha256': hashes, 'findings': findings, 'blockers': blockers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--requirements', required=True, help='Frozen root-relative JSON file')
    parser.add_argument('--review', required=True, help='Independent root-relative JSON record')
    args = parser.parse_args()
    try:
        result = inspect(args.root, args.requirements, args.review)
    except (OSError, ValueError, RuntimeError) as exc:
        result = {'status': 'invalid', 'errors': [str(exc)]}
    result.update(authority='advisory_only',
                  not_verified=['reviewer independence', 'meaning of cells or evidence',
                                'case correctness', 'learner outcomes'])
    print(json.dumps(result, sort_keys=True, indent=2))
    return {'consistent_recorded_evidence': 0, 'blocked': 1, 'invalid': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
