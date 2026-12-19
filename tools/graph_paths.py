#!/usr/bin/env python3
"""Inspect explicit learning-path declarations and local file bindings, read-only."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from validate import validate

ROLES = ('source', 'demand', 'prerequisite', 'theory_explanation',
         'coding_practice', 'independent_assessment', 'feedback')
SHA256 = re.compile(r'[0-9a-f]{64}\Z')
LIMITATIONS = [
    'Only explicitly declared demands, roles, direct edges and local files are checked; undeclared learning requirements are not discovered.',
    'Role labels, provenance locators, revision/origin claims and assessment support conditions are declarations, not semantic verification.',
    'Current SHA-256 bindings establish local byte equality, not source authenticity, official status, truth or educational adequacy.',
    'Reviewer independence, unaided learner performance, timing, execution and contest readiness are not checked.',
    'This opt-in report is advisory and does not change the legacy structural validator or any earlier quality evaluation.',
]


def _json_errors(value, name):
    """Reject non-JSON values without relying on stdout's Unicode encoding."""
    errors, pending = [], [(value, name, frozenset())]
    while pending:
        item, location, ancestors = pending.pop()
        if isinstance(item, (dict, list)):
            if id(item) in ancestors:
                errors.append({'path': location, 'code': 'invalid_json', 'message': 'Cyclic containers are not JSON input.'})
                continue
            ancestors = ancestors | {id(item)}
        if isinstance(item, str):
            if any(0xD800 <= ord(char) <= 0xDFFF for char in item):
                errors.append({'path': location, 'code': 'invalid_unicode', 'message': 'Lone Unicode surrogates are not allowed.'})
        elif isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str):
                    errors.append({'path': location, 'code': 'invalid_json', 'message': 'Object keys must be strings.'})
                else:
                    pending.extend([(key, location + '.key', ancestors), (child, location + '.' + key, ancestors)])
        elif isinstance(item, list):
            pending.extend((child, f'{location}[{i}]', ancestors) for i, child in enumerate(item))
        elif item is None or type(item) in (bool, int):
            pass
        elif isinstance(item, float) and math.isfinite(item):
            pass
        else:
            errors.append({'path': location, 'code': 'invalid_json', 'message': 'Only finite JSON values are allowed.'})
    return errors


def _digest(path, snapshots):
    """Keep one read per resolved file, only for this inspection."""
    if path not in snapshots:
        raw = path.read_bytes()
        snapshots[path] = (hashlib.sha256(raw).hexdigest(), raw if path.suffix.lower() == '.ipynb' else None)
    return snapshots[path][0]


def mirrored_items(books):
    """Link tagged student questions to tagged solutions under exact prompt copies.

    A question starts a section, ending at the next question or book boundary.
    Only a question repeated in a section with solutions and one without them
    gives us a link. Cell IDs, numbering and criterion names remain opaque.
    """
    questions, answers = {}, {}
    for book, cells in books.items():
        if not isinstance(cells, list):
            raise ValueError('Expected a notebook cell list')
        current, ids = None, set()
        for cell in cells:
            if not isinstance(cell, dict) or not isinstance(cell.get('metadata'), dict):
                raise ValueError('Invalid notebook cell metadata')
            name, tags = cell.get('id'), cell['metadata'].get('tags', [])
            if name is not None:
                if not isinstance(name, str) or name in ids:
                    raise ValueError('Invalid or duplicate notebook cell ID')
                ids.add(name)
            if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
                raise ValueError('Invalid notebook cell tags')
            if 'question' not in tags and 'solution' not in tags:
                continue
            if not name or tags.count('question') + tags.count('solution') != 1:
                raise ValueError('A tagged cell needs an ID and one unambiguous role')
            source = cell.get('source')
            if isinstance(source, list) and all(isinstance(line, str) for line in source):
                source = ''.join(source)
            if not isinstance(source, str) or not source.strip():
                raise ValueError('Invalid tagged cell source')
            if 'question' in tags:
                current = (book, name)
                questions[current] = source
            elif current is not None:
                answers[book, name] = current
    teachers = set(answers.values())
    students = questions.keys() - teachers
    shared = {questions[k] for k in teachers} & {questions[k] for k in students}
    return ({k: questions[k] for k in students if questions[k] in shared},
            {k: questions[q] for k, q in answers.items() if questions[q] in shared})


def inspect_paths(graph, path_spec, root):
    """Return advisory gap/staleness findings; never infer roles or mutate inputs.

    root is the explicit local provenance root. Status precedence is invalid,
    stale, gap, declared_path_complete. All submitted paths are requirements.
    """
    return _inspect_paths(graph, path_spec, root, {})


def _inspect_paths(graph, path_spec, root, snapshots):
    report = {'authority': 'advisory_only', 'status': 'invalid', 'synthetic': None,
              'errors': [], 'findings': [], 'warnings': [], 'paths': [], 'bindings': [],
              'verification': {'semantics': 'not_checked', 'source_authenticity': 'not_checked',
                               'learner_independence': 'not_checked'},
              'limitations': list(LIMITATIONS)}
    errors, findings = report['errors'], report['findings']

    def error(location, code, message):
        errors.append({'path': location, 'code': code, 'message': message})

    def gap(location, code, message, status='gap'):
        findings.append({'path': location, 'code': code, 'message': message, 'status': status})

    def string(value, location):
        if value is None:
            gap(location, 'missing_metadata', 'A nonempty string is required.')
            return None
        if not isinstance(value, str) or not value.strip():
            error(location, 'invalid_value', 'Expected a nonempty string.')
            return None
        return value

    errors.extend(_json_errors(graph, 'graph'))
    errors.extend(_json_errors(path_spec, 'path_spec'))
    if errors:
        return report
    structural_errors, report['warnings'] = validate(graph)
    for message in structural_errors:
        error('graph', 'invalid_graph', message)
    if not isinstance(path_spec, dict):
        error('path_spec', 'invalid_type', 'Path specification must be an object.')
        return report
    if errors:
        return report
    try:
        report['graph_sha256'] = hashlib.sha256(json.dumps(graph, sort_keys=True, separators=(',', ':'),
                                                          ensure_ascii=True, allow_nan=False).encode()).hexdigest()
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        error('graph', 'invalid_json', 'Cannot serialize graph: ' + str(exc))
        return report
    if 'schema_version' not in path_spec:
        gap('schema_version', 'missing_metadata', 'Explicit schema_version 1 is required.')
    elif type(path_spec['schema_version']) is not int or path_spec['schema_version'] != 1:
        error('schema_version', 'invalid_version', 'Expected integer schema_version 1.')
    if 'synthetic' not in path_spec:
        gap('synthetic', 'missing_metadata', 'Explicit synthetic boolean is required.')
    elif type(path_spec['synthetic']) is not bool:
        error('synthetic', 'invalid_type', 'Expected a boolean.')
    else:
        report['synthetic'] = path_spec['synthetic']
    try:
        local_root = Path(root).resolve(strict=True)
        if not local_root.is_dir():
            raise ValueError('Root must be a directory.')
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        error('root', 'invalid_root', str(exc))
        return report
    nodes = {node['id']: node for node in graph['nodes']}
    required = path_spec.get('required_demands')
    if required is None or required == []:
        gap('required_demands', 'missing_required_demands', 'Declare at least one required demand; empty scope cannot pass.')
        required = []
    elif not isinstance(required, list):
        error('required_demands', 'invalid_type', 'Expected an array of demand node IDs.')
        required = []
    required_ids = set()
    for i, value in enumerate(required):
        demand = string(value, f'required_demands[{i}]')
        if demand is not None:
            if demand in required_ids:
                error(f'required_demands[{i}]', 'duplicate_demand', 'Required demand IDs must be distinct.')
            required_ids.add(demand)
            if demand not in nodes:
                gap(f'required_demands[{i}]', 'missing_node', 'Required demand node is absent from the graph: ' + demand)
    declarations = path_spec.get('paths')
    if declarations is None or declarations == []:
        gap('paths', 'missing_path_declarations', 'Declare explicit seven-role paths for the required demands.')
        declarations = []
    elif not isinstance(declarations, list):
        error('paths', 'invalid_type', 'Expected an array of path declarations.')
        declarations = []
    ids, covered = set(), set()
    edges = {(edge['from'], edge['to'], edge['type']): i for i, edge in enumerate(graph['edges'])}

    for i, declaration in enumerate(declarations):
        location = f'paths[{i}]'
        before = (len(errors), len(findings))
        result = {'id': None, 'status': 'gap', 'edges': []}
        report['paths'].append(result)
        if not isinstance(declaration, dict):
            error(location, 'invalid_type', 'Path declaration must be an object.')
            result['status'] = 'invalid'
            continue
        identifier = string(declaration.get('id'), location + '.id')
        result['id'] = identifier
        if identifier is not None:
            if identifier in ids:
                error(location + '.id', 'duplicate_path', 'Path IDs must be distinct.')
            ids.add(identifier)
        if 'comparison_id' in declaration:
            string(declaration['comparison_id'], location + '.comparison_id')
            result['comparison_id'] = declaration['comparison_id']
        roles = declaration.get('roles')
        if roles is None:
            gap(location + '.roles', 'missing_roles', 'All seven role assignments are required.')
            roles = {}
        elif not isinstance(roles, dict):
            error(location + '.roles', 'invalid_type', 'Roles must be an object.')
            roles = {}
        for extra in sorted(set(roles) - set(ROLES)):
            error(location + '.roles.' + extra, 'unknown_role', 'Unknown role; use the fixed seven-role contract.')
        selected = {}
        for role in ROLES:
            node_id = string(roles.get(role), location + '.roles.' + role)
            if node_id is not None:
                selected[role] = node_id
                if node_id not in nodes:
                    gap(location + '.roles.' + role, 'missing_node', 'Declared role node is absent: ' + node_id)
                elif nodes[node_id]['status'] in ('blocked', 'superseded'):
                    gap(location + '.roles.' + role, 'inactive_node', 'A blocked or superseded node cannot supply a current route.')
        if len(set(selected.values())) != len(selected):
            gap(location + '.roles', 'collapsed_roles', 'Each of the seven roles must have a distinct node ID.')
        demand = selected.get('demand')
        if demand is not None:
            covered.add(demand)
            if demand not in required_ids:
                error(location + '.roles.demand', 'unscoped_demand', 'Path demand must be listed in required_demands.')
        for prior, following in zip(ROLES, ROLES[1:]):
            if prior not in selected or following not in selected:
                continue
            src, dst = selected[prior], selected[following]
            candidates = ((src, dst, 'supports'), (src, dst, 'informs'), (dst, src, 'depends_on'))
            match = next((key for key in candidates if key in edges), None)
            if match is None:
                gap(location + '.roles.' + following, 'missing_edge',
                    f'No direct supports/informs {src} -> {dst} or depends_on {dst} -> {src} edge.')
            else:
                result['edges'].append({'prior_role': prior, 'next_role': following,
                                        'from': match[0], 'to': match[1], 'type': match[2], 'graph_edge_index': edges[match]})
        assessment = declaration.get('assessment')
        if assessment is None:
            gap(location + '.assessment', 'missing_assessment_conditions', 'Explicit independent-task support and answer conditions are required.')
        elif not isinstance(assessment, dict):
            error(location + '.assessment', 'invalid_type', 'Assessment conditions must be an object.')
        else:
            independent = assessment.get('independent')
            if independent is None:
                gap(location + '.assessment.independent', 'missing_assessment_conditions', 'Declare whether the task is independent.')
            elif type(independent) is not bool:
                error(location + '.assessment.independent', 'invalid_type', 'Expected a boolean.')
            elif not independent:
                gap(location + '.assessment.independent', 'assisted_assessment', 'An explicitly assisted assessment does not supply this role.')
            for field in ('allowed_support', 'answer_conditions'):
                string(assessment.get(field), location + '.assessment.' + field)
        provenance = declaration.get('provenance')
        if provenance is None:
            gap(location + '.provenance', 'missing_provenance', 'Per-role local provenance bindings are required.')
            provenance = {}
        elif not isinstance(provenance, dict):
            error(location + '.provenance', 'invalid_type', 'Provenance must be an object keyed by role.')
            provenance = {}
        for extra in sorted(set(provenance) - set(ROLES)):
            error(location + '.provenance.' + extra, 'unknown_role', 'Unknown provenance role.')
        for role in ROLES:
            bound_location = location + '.provenance.' + role
            binding = provenance.get(role)
            if binding is None:
                gap(bound_location, 'missing_provenance', 'A local byte binding for this role is required.')
                continue
            if not isinstance(binding, dict):
                error(bound_location, 'invalid_type', 'Expected a provenance object.')
                continue
            for field in ('origin', 'revision', 'locator'):
                string(binding.get(field), bound_location + '.' + field)
            filename = string(binding.get('path'), bound_location + '.path')
            expected = string(binding.get('sha256'), bound_location + '.sha256')
            if expected is not None and not SHA256.fullmatch(expected):
                error(bound_location + '.sha256', 'invalid_sha256', 'Expected 64 lowercase hexadecimal characters.')
                expected = None
            if filename is None or expected is None:
                continue
            entry = {'path_id': identifier, 'role': role, 'node_id': selected.get(role),
                     'path': filename, 'expected_sha256': expected, 'actual_sha256': None, 'status': 'unavailable'}
            report['bindings'].append(entry)
            relative = Path(filename)
            if relative.is_absolute() or '..' in relative.parts:
                error(bound_location + '.path', 'unsafe_path', 'Use a root-relative local path without parent traversal.')
                continue
            try:
                actual_path = (local_root / relative).resolve(strict=True)
                if not actual_path.is_relative_to(local_root):
                    error(bound_location + '.path', 'unsafe_path', 'Resolved file escapes the local root.')
                    continue
                if not actual_path.is_file():
                    gap(bound_location + '.path', 'unavailable_file', 'Binding must name a regular file.')
                    continue
                entry['actual_sha256'] = _digest(actual_path, snapshots)
                entry['status'] = 'current' if entry['actual_sha256'] == expected else 'stale'
                if entry['status'] == 'stale':
                    gap(bound_location + '.sha256', 'stale_binding', 'Declared SHA-256 differs from current local file bytes.', 'stale')
            except (OSError, RuntimeError, ValueError) as exc:
                gap(bound_location + '.path', 'unavailable_file', 'Cannot read bound regular file: ' + str(exc))
        local_findings = findings[before[1]:]
        result['status'] = ('invalid' if len(errors) > before[0] else
                            'stale' if any(item['status'] == 'stale' for item in local_findings) else
                            'gap' if local_findings else 'declared_path_complete')
    for demand in sorted(required_ids - covered):
        gap('paths', 'uncovered_demand', 'No seven-role declaration covers required demand: ' + demand)
    report['status'] = ('invalid' if errors else 'stale' if any(item['status'] == 'stale' for item in findings)
                        else 'gap' if findings else 'declared_path_complete')
    return report


SEMANTIC_DIMENSIONS = ('problem_specific_key', 'feedback', 'independent_assessment')


def _review_items(declarations, records, snapshots, issue):
    """Check direct cell bindings only when both editions repeat tagged questions."""
    roles = ('independent_assessment', 'feedback')
    scope = {route[role]['sha256'] for route in declarations.values() for role in roles}
    try:
        books = {digest: json.loads(raw, object_pairs_hook=_pairs)['cells']
                 for digest, raw in snapshots.values() if raw is not None and digest in scope}
        questions, answers = mirrored_items(books)
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        issue('semantic_review', 'invalid_notebook', str(exc), 'invalid')
        return
    linked_cells = questions.keys() | answers.keys()
    for pair, (location, evidence) in records.items():
        route = declarations[pair]
        anchors = {role: (route[role]['sha256'], route[role]['locator'].removeprefix('cell:')) for role in roles}
        question, feedback = anchors['independent_assessment'], anchors['feedback']
        if linked_cells.isdisjoint(anchors.values()):
            continue
        owner = questions.get(question)
        if owner is None or answers.get(feedback) != owner:
            issue(location + '.feedback', 'mismatched_feedback',
                  f'{pair[0]}: {feedback[1]} does not belong to {question[1]}.')
            continue
        for dimension, refs in evidence.items():
            target = location + '.' + dimension + '.evidence'
            index = questions if dimension == 'independent_assessment' else answers
            linked = [ref for ref in refs if ref in linked_cells]
            if len(linked) != len(set(linked)):
                issue(target, 'duplicate_item_binding', f'{pair[0]}: repeated tagged cell.')
            wrong = [ref[1] for ref in linked if index.get(ref) != owner]
            if wrong:
                issue(target, 'mismatched_item_binding',
                      f'{pair[0]}: {", ".join(wrong)} cannot supply {dimension} for {question[1]}.')
            elif dimension in anchors and anchors[dimension] not in refs:
                issue(target, 'missing_item_binding', f'{pair[0]}: missing {anchors[dimension][1]}.')


def canonical_sha256(value):
    """Bind parsed JSON content; this is not the raw-file digest."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def inspect_semantic_review(graph, path_spec, review, root):
    """Check a separately recorded content review against the current declaration.

    This validates review scope and local byte bindings, then preserves the
    reviewer's problem-specific judgments. It never derives those judgments
    from labels, arbitrary locators, key text, or matching hashes.
    """
    return inspect_reviews(graph, path_spec, review, root)[1]


def inspect_reviews(graph, path_spec, review, root):
    """Return both advisory reports from one local snapshot and graph check."""
    snapshots = {}
    mechanical = _inspect_paths(graph, path_spec, root, snapshots)
    report = {'authority': 'advisory_only', 'status': 'gap',
              'mechanical_status': mechanical['status'], 'synthetic': mechanical.get('synthetic'),
              'errors': [], 'findings': [], 'comparisons': [], 'bindings': [],
              'verification': {'semantics': 'recorded_judgment_only',
                               'reviewer_independence': 'not_checked',
                               'learner_independence': 'not_observed'},
              'limitations': [
                  'A current review record preserves an explicit content judgment; it is not automated semantic verification.',
                  'Locators, reviewer identity, review method and judgments remain declarations; matching bytes do not make a wrong judgment true.',
                  'Only the declared paths and supplied review evidence are in scope; omitted demands and whole-lesson adequacy are not established.',
                  'Task design, actual unaided learner performance, learning effect and contest readiness remain separate.']}
    errors, findings = report['errors'], report['findings']

    def issue(location, code, message, status='gap'):
        target = errors if status == 'invalid' else findings
        target.append({'path': location, 'code': code, 'message': message, 'status': status})

    def nonempty(value, location):
        if not isinstance(value, str) or not value.strip():
            issue(location, 'missing_review_metadata', 'A nonempty review string is required.')
            return False
        return True

    if mechanical['status'] != 'declared_path_complete':
        issue('paths', 'mechanical_path_' + mechanical['status'],
              'The separately reviewed path must also pass current declaration and byte checks.',
              'invalid' if mechanical['status'] == 'invalid' else mechanical['status'])
    if review is None:
        issue('semantic_review', 'missing_semantic_review',
              'A separate current problem-specific content review is required.')
    else:
        errors.extend(_json_errors(review, 'semantic_review'))
        if not isinstance(review, dict):
            issue('semantic_review', 'invalid_type', 'Semantic review must be an object.', 'invalid')
        elif not errors:
            if type(review.get('schema_version')) is not int or review['schema_version'] != 1:
                issue('semantic_review.schema_version', 'invalid_version', 'Expected integer schema_version 1.', 'invalid')
            if type(review.get('synthetic')) is not bool or review['synthetic'] != mechanical.get('synthetic'):
                issue('semantic_review.synthetic', 'synthetic_mismatch', 'Review and path specification must have the same explicit synthetic marker.', 'invalid')
            for field, value in (('graph_sha256', graph), ('path_spec_sha256', path_spec)):
                try:
                    digest = canonical_sha256(value)
                except (TypeError, ValueError, OverflowError, RecursionError):
                    issue('semantic_review.' + field, 'invalid_json', 'Cannot bind invalid JSON content.', 'invalid')
                    continue
                expected = review.get(field)
                if not isinstance(expected, str) or not SHA256.fullmatch(expected):
                    issue('semantic_review.' + field, 'invalid_sha256', 'Expected a canonical content SHA-256.', 'invalid')
                elif digest != expected:
                    issue('semantic_review.' + field, 'stale_semantic_review', 'Content changed since this review record.', 'stale')
            reviewer = review.get('reviewer')
            if not isinstance(reviewer, dict):
                issue('semantic_review.reviewer', 'missing_reviewer', 'Record a reviewer identity and direct-review method.')
            else:
                for field in ('id', 'method'):
                    nonempty(reviewer.get(field), 'semantic_review.reviewer.' + field)
            declarations = path_spec.get('paths', []) if isinstance(path_spec, dict) else []
            expected_pairs = {}
            for declaration in declarations if isinstance(declarations, list) else []:
                if isinstance(declaration, dict):
                    pid, cid = declaration.get('id'), declaration.get('comparison_id')
                    if nonempty(cid, 'paths.comparison_id') and isinstance(pid, str):
                        expected_pairs[pid, cid] = declaration.get('provenance')
            comparisons = review.get('comparisons')
            if not isinstance(comparisons, list):
                issue('semantic_review.comparisons', 'missing_comparison_reviews', 'Explicit per-path comparison reviews are required.')
                comparisons = []
            seen = {}
            try:
                local_root = Path(root).resolve(strict=True)
            except (OSError, RuntimeError, TypeError, ValueError):
                local_root = None
            for i, comparison in enumerate(comparisons):
                location = f'semantic_review.comparisons[{i}]'
                if not isinstance(comparison, dict):
                    issue(location, 'invalid_type', 'Comparison review must be an object.', 'invalid')
                    continue
                pid, cid = comparison.get('path_id'), comparison.get('comparison_id')
                if not (nonempty(pid, location + '.path_id') and nonempty(cid, location + '.comparison_id')):
                    continue
                pair = (pid, cid)
                if pair in seen:
                    issue(location, 'duplicate_comparison_review', 'Review each declared path/comparison once.', 'invalid')
                references = {dimension: [] for dimension in SEMANTIC_DIMENSIONS}
                seen[pair] = (location, references)
                if pair not in expected_pairs:
                    issue(location, 'unscoped_comparison_review', 'Review does not match a current declared path/comparison.', 'invalid')
                result = {'path_id': pid, 'comparison_id': cid, 'judgments': {}}
                report['comparisons'].append(result)
                for dimension in SEMANTIC_DIMENSIONS:
                    item_location = location + '.' + dimension
                    item = comparison.get(dimension)
                    if not isinstance(item, dict):
                        issue(item_location, 'missing_semantic_dimension', 'Record this problem-specific review dimension.')
                        continue
                    judgment = item.get('judgment')
                    result['judgments'][dimension] = judgment
                    if judgment not in ('met', 'gap', 'uncertain'):
                        issue(item_location + '.judgment', 'invalid_judgment', 'Use met, gap or uncertain.', 'invalid')
                    elif judgment != 'met':
                        issue(item_location, 'reviewed_' + dimension + '_' + judgment,
                              'Recorded content judgment: ' + judgment + '.', judgment)
                    nonempty(item.get('rationale'), item_location + '.rationale')
                    evidence = item.get('evidence')
                    if not isinstance(evidence, list) or not evidence:
                        issue(item_location + '.evidence', 'missing_review_evidence', 'At least one current local evidence binding is required.')
                        continue
                    for j, binding in enumerate(evidence):
                        bound_location = f'{item_location}.evidence[{j}]'
                        if not isinstance(binding, dict):
                            issue(bound_location, 'invalid_type', 'Evidence binding must be an object.', 'invalid')
                            continue
                        name, expected = binding.get('path'), binding.get('sha256')
                        valid_name = nonempty(name, bound_location + '.path')
                        nonempty(binding.get('locator'), bound_location + '.locator')
                        if not isinstance(expected, str) or not SHA256.fullmatch(expected):
                            issue(bound_location + '.sha256', 'invalid_sha256', 'Expected a local byte SHA-256.', 'invalid')
                            continue
                        if not valid_name:
                            continue
                        relative = Path(name)
                        if relative.is_absolute() or '..' in relative.parts:
                            issue(bound_location + '.path', 'unsafe_path', 'Use a root-relative path without parent traversal.', 'invalid')
                            continue
                        entry = {'comparison_id': cid, 'path_id': pid, 'dimension': dimension,
                                 'path': name, 'locator': binding.get('locator'), 'expected_sha256': expected,
                                 'actual_sha256': None, 'status': 'unavailable'}
                        report['bindings'].append(entry)
                        try:
                            if local_root is None:
                                raise ValueError('Local evidence root is unavailable.')
                            actual = (local_root / relative).resolve(strict=True)
                            if not actual.is_relative_to(local_root):
                                issue(bound_location + '.path', 'unsafe_path', 'Evidence path escapes root.', 'invalid')
                                continue
                            if not actual.is_file():
                                raise ValueError('Evidence must be a regular file.')
                            entry['actual_sha256'] = _digest(actual, snapshots)
                            entry['status'] = 'current' if entry['actual_sha256'] == expected else 'stale'
                            if entry['status'] == 'stale':
                                issue(bound_location, 'stale_review_evidence', 'Evidence bytes changed since review.', 'stale')
                            elif isinstance(entry['locator'], str):
                                references[dimension].append((expected, entry['locator'].removeprefix('cell:')))
                        except (OSError, RuntimeError, TypeError, ValueError) as exc:
                            issue(bound_location, 'unavailable_review_evidence', 'Cannot read evidence: ' + str(exc))
            for pid, cid in sorted(expected_pairs.keys() - seen):
                issue('semantic_review.comparisons', 'missing_comparison_review',
                      'Missing current review for ' + pid + ' / ' + cid + '.')
            if not expected_pairs:
                issue('semantic_review.comparisons', 'empty_review_scope', 'Empty semantic review scope cannot pass.')
            if not errors and mechanical['status'] == 'declared_path_complete' and not any(
                    f['status'] == 'stale' for f in findings):
                _review_items(expected_pairs, seen, snapshots, issue)
    report['status'] = ('invalid' if errors else 'stale' if any(f.get('status') == 'stale' for f in findings)
                        else 'gap' if any(f.get('status') == 'gap' for f in findings)
                        else 'uncertain' if findings else 'recorded_design_met')
    return mechanical, report


# A consistent short name for callers using the other read-only inspectors.
inspect = inspect_paths


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + key)
        result[key] = value
    return result


def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Non-finite JSON number: ' + value)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph', type=Path)
    parser.add_argument('--spec', type=Path, help='Explicit path specification; defaults to graph.path_spec or an empty spec.')
    parser.add_argument('--root', type=Path, help='Local provenance root; defaults to graph parent directory.')
    parser.add_argument('--semantic-review', type=Path, help='Separately recorded problem-specific content review; never inferred from path completeness.')
    args = parser.parse_args()
    try:
        graph = load_json(args.graph)
        spec = load_json(args.spec) if args.spec else graph.get('path_spec', {}) if isinstance(graph, dict) else {}
        root = args.root if args.root is not None else args.graph.resolve().parent
        report = (inspect_reviews(graph, spec, load_json(args.semantic_review), root)[1]
                  if args.semantic_review else inspect_paths(graph, spec, root))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(json.dumps({'authority': 'advisory_only', 'status': 'invalid',
                          'errors': [{'path': 'input', 'code': 'unreadable_input', 'message': str(exc)}]}))
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False))
    return 2 if report['status'] == 'invalid' else 0 if report['status'] in ('declared_path_complete', 'recorded_design_met') else 1


if __name__ == '__main__':
    raise SystemExit(main())
