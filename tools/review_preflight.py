#!/usr/bin/env python3
"""Read current local review evidence together; never execute or update a cycle."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import contest_depth
import discovery_loop
import graph_paths
import workflow


def local_file(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError('Expected a root-relative local file path')
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('File is missing or outside the selected root: ' + ascii(name))
    return path


def local_source_path(root, uri):
    """Resolve declared local URIs conservatively; never fetch external sources.

    Bare values name root-relative files, including filenames containing colons.
    File URIs may name a root-relative path or an absolute path inside root.
    URI authorities, queries and fragments are unsupported for local files.
    Explicit scheme:// URIs are external declarations and remain unverified.
    """
    if not isinstance(uri, str) or not uri:
        raise ValueError('Expected a nonempty source URI')
    if any(ord(char) < 32 or ord(char) == 127 for char in uri):
        raise ValueError('Source URI contains whitespace or control characters: ' + ascii(uri))
    explicit_uri = re.match(r'^[A-Za-z][A-Za-z0-9+.-]*://', uri)
    file_uri = uri[:5].lower() == 'file:'
    web_uri = uri.lower().startswith(('http:', 'https:'))
    if not (explicit_uri or file_uri or web_uri):
        return uri
    if ' ' in uri:
        raise ValueError('Source URI must percent-encode spaces: ' + ascii(uri))
    if re.search(r'%(?![0-9A-Fa-f]{2})', uri):
        raise ValueError('Source URI has an invalid percent escape: ' + ascii(uri))
    parsed = urlsplit(uri)
    if file_uri:
        if parsed.netloc or '?' in uri or '#' in uri:
            raise ValueError('Local file URI must have no authority, query or fragment: ' + ascii(uri))
        name = unquote(parsed.path, encoding='utf-8', errors='strict')
        if not name:
            raise ValueError('Local file URI has no path: ' + ascii(uri))
        path = Path(name)
        if path.is_absolute():
            path = path.resolve()
            if not path.is_relative_to(root):
                raise ValueError('Local file URI is outside the selected root: ' + ascii(uri))
            return str(path.relative_to(root))
        return name
    if not parsed.netloc or not parsed.hostname:
        raise ValueError('External source URI must have a host: ' + ascii(uri))
    # Accessing port also rejects malformed bracket/port declarations without IO.
    parsed.port
    return None


def load(path):
    return json.loads(path.read_text(encoding='utf-8'), parse_constant=contest_depth.reject_constant,
                      object_pairs_hook=contest_depth.unique_pairs)


def context_manifests(depth_bundle, graph, paths, semantic_review=None, sources=None, discovery_state=None):
    """Content bindings needed before a fresh aggregate workflow review."""
    values = [('depth', depth_bundle), ('graph', graph), ('paths', paths)]
    if semantic_review is not None:
        values.append(('semantic-review', semantic_review))
    if sources is not None:
        values.append(('source-catalog', sources))
    result = [{'id': 'review:' + name, 'revision': 'review-preflight-v1',
             'sha256': hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                                separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()}
            for name, value in values]
    if discovery_state is not None:
        result.append(discovery_loop.manifest(discovery_state))
    return result


def preflight(root, depth_bundle, graph, paths, state, quality_bundle=None, semantic_review=None, discovery_state=None, legacy_scope=False):
    try:
        root = Path(root).resolve()
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        return {'authority': 'advisory_only', 'status': 'invalid', 'errors': [str(exc)]}
    if (any(not isinstance(value, dict) for value in (depth_bundle, graph, paths, state)) or
            not isinstance(depth_bundle.get('target', {}), dict) or
            not isinstance(state.get('context', {}), dict)):
        return {'authority': 'advisory_only', 'status': 'invalid',
                'errors': ['Depth, graph, paths, state, target and context must be objects.']}
    blockers, errors, bindings, unverified_sources = [], [], [], []
    def block(code, detail):
        blockers.append({'code': code, 'detail': detail})
    notebook = None
    def bind(path, expected, kind, source_id=None, uri=None):
        nonlocal notebook
        try:
            raw = local_file(root, path).read_bytes()
            actual = hashlib.sha256(raw).hexdigest()
            if kind == 'artifact' and path.lower().endswith('.ipynb'):
                notebook = raw
            matched = actual == expected
            binding = {'kind': kind, 'path': path, 'expected_sha256': expected,
                       'actual_sha256': actual, 'matched': matched}
            if source_id is not None:
                binding.update(source_id=source_id, uri=uri)
            bindings.append(binding)
            if not matched:
                block('stale_' + kind, path)
            return actual
        except (OSError, RuntimeError, ValueError, UnicodeError) as exc:
            block('unreadable_' + kind, str(exc))
            return None

    depth_report = contest_depth.inspect(depth_bundle)
    graph_report, semantic_report = graph_paths.inspect_reviews(graph, paths, semantic_review, root)
    state_errors, state_warnings = workflow.validate_state(state)
    errors.extend(state_errors)
    if depth_report['errors']:
        errors.append('Invalid contest-depth bundle')
    if graph_report['status'] == 'invalid':
        errors.append('Invalid graph path declaration')
    if semantic_report['status'] == 'invalid':
        errors.append('Invalid graph semantic review')
    if semantic_review is None:
        block('missing_semantic_review', 'A current content review of each declared path is required; role declarations alone do not establish adequacy.')
    elif semantic_report['status'] != 'recorded_design_met':
        block('semantic_review_' + semantic_report['status'], 'Read the scoped content-review judgments; learner performance remains unobserved.')
    if depth_report['status'] != 'recorded_met':
        block('contest_depth_' + depth_report['status'], 'Read scoped findings; learner outcomes remain separate.')
    if graph_report['status'] != 'declared_path_complete':
        block('graph_paths_' + graph_report['status'], 'Missing or stale declared paths cannot be reused.')

    target = depth_bundle.get('target', {}) if isinstance(depth_bundle, dict) else {}
    actual = bind(target.get('artifact'), target.get('artifact_sha256'), 'artifact')
    current_manifest = state.get('context', {}).get('artifact') if isinstance(state, dict) else None
    if not isinstance(current_manifest, dict) or actual is None or current_manifest.get('sha256') != actual:
        block('workflow_artifact_stale', 'Workflow artifact digest does not bind the actual depth-review artifact.')

    # A feedback and assessment pair can be internally consistent but belong to
    # another decision. Use independently recorded notebook locators when both
    # reports identify cells of this exact artifact. Free-text citations remain
    # for the reviewer and are not treated as cell identifiers.
    cell_ids = None
    if notebook is not None:
        try:
            book = json.loads(notebook.decode('utf-8'), parse_constant=contest_depth.reject_constant,
                              object_pairs_hook=contest_depth.unique_pairs)
            ids = [cell['id'] for cell in book['cells'] if isinstance(cell.get('id'), str)]
            cell_ids = set(ids)
            if len(ids) != len(cell_ids):
                errors.append('Duplicate task cell ID in the reviewed artifact')
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
            errors.append('Cannot index the notebook for task alignment: ' + str(exc))

    declared_paths = paths.get('paths', []) if isinstance(paths, dict) else []
    declared_paths = declared_paths if isinstance(declared_paths, list) else []
    comparisons = depth_bundle.get('comparisons', [])
    for comparison in comparisons if isinstance(comparisons, list) else []:
        if not isinstance(comparison, dict):
            continue
        cid = comparison.get('id')
        matching = [p for p in declared_paths if isinstance(p, dict) and p.get('comparison_id') == cid]
        if not matching:
            block('comparison_path_missing', cid)
        elif not any(any(isinstance(v, dict) and v.get('path') == target.get('artifact') and
                         v.get('sha256') == target.get('artifact_sha256')
                         for v in p.get('provenance', {}).values())
                     for p in matching if isinstance(p.get('provenance'), dict)):
            block('comparison_artifact_unbound', cid)
        if cell_ids is not None:
            refs = comparison.get('student_task_locators')
            refs = [v for v in refs if isinstance(v, str)] if isinstance(refs, list) else []
            task = {r.removeprefix('cell:') for r in refs}
            missing = {r[5:] for r in refs if r.startswith('cell:')} - cell_ids
            if missing:
                block('comparison_task_missing', {'comparison': cid, 'cells': sorted(missing)})
            for path in matching:
                provenance = path.get('provenance')
                row = provenance.get('independent_assessment') if isinstance(provenance, dict) else None
                if not isinstance(row, dict) or row.get('path') != target['artifact']:
                    continue
                locator = str(row.get('locator', ''))
                ref = locator.removeprefix('cell:')
                if locator.startswith('cell:') and ref not in cell_ids:
                    block('comparison_task_missing', {'comparison': cid, 'cells': [ref]})
                elif task & cell_ids and ref in cell_ids and ref not in task:
                    block('comparison_task_mismatch', {'comparison': cid, 'path': path.get('id'),
                                                      'expected': sorted(task & cell_ids), 'found': ref})

    markers = [depth_report.get('synthetic'), graph_report.get('synthetic'),
               state.get('synthetic') if isinstance(state, dict) else None]
    if any(type(v) is not bool for v in markers) or len(set(markers)) != 1:
        block('synthetic_context_mismatch', 'Depth, paths and state must declare the same synthetic status.')
    quality_report = None
    if quality_bundle is not None:
        import quality
        try:
            quality_report = quality.evaluate(quality_bundle, root)
            if quality_report['status'] != 'passed' or not quality_report['ready_for_review']:
                block('quality_not_ready', quality_report['status'])
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError) as exc:
            errors.append('Quality evaluation unavailable: ' + str(exc))

    discovery_report = None
    real_context = state.get('synthetic') is False
    if legacy_scope:
        block('legacy_inspection_not_readiness', 'Historical registered comparisons only; no broad readiness or completion claim is supported.')
    if discovery_state is None:
        if real_context or any(item.get('id') == 'review:discovery' for item in state.get('context', {}).get('inputs', []) if isinstance(item, dict)):
            block('discovery_missing', 'Seed an external frontier and run source discovery, direct reading, requirement extraction and actual-lesson comparison.')
    else:
        try:
            # evaluate() already replayed the session and checked live source
            # bytes. Reuse only this invocation's report for the exact session.
            evaluated = quality_report.get('discovery') if quality_report else None
            if evaluated and evaluated.get('session_sha256') == discovery_loop.digest(discovery_state):
                discovery_report = evaluated
            else:
                discovery_report = discovery_loop.inspect(discovery_state, root)
                if evaluated:
                    block('discovery_session_mismatch', 'The supplied session differs from the quality bundle session.')
            if discovery_report['synthetic'] != state.get('synthetic'):
                block('discovery_synthetic_mismatch', 'Discovery and review must have the same real/synthetic declaration.')
            scope = discovery_report['scope']
            discovery_artifact = scope.get('artifact_path', scope['lesson_path'])
            if discovery_artifact != target.get('artifact'):
                block('discovery_artifact_mismatch', 'Discovery must bind the same reviewed artifact; a projection additionally needs artifact_path/artifact_sha256.')
            if not discovery_report['ready_for_review']:
                block('discovery_' + discovery_report['status'], discovery_report['queue'])
            # All actively covered demands need a graph binding. Deferred/out-of-scope
            # placement remains visible without forcing later concepts into this lesson.
            mapped = {p.get('discovery_demand_id') for p in declared_paths if isinstance(p, dict)}
            for comparison in discovery_report['comparisons']:
                did = comparison['demand_id']
                if comparison['judgment'] == 'covered' and did not in discovery_report['retired_demands'] and did not in mapped:
                    block('discovery_demand_path_missing', did)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, UnicodeError) as exc:
            errors.append('Invalid discovery session: ' + str(exc))
    required_inputs = context_manifests(depth_bundle, graph, paths, semantic_review, state.get('sources')) if not errors else []
    if not errors and discovery_report:
        required_inputs.append({'id': 'review:discovery', 'revision': discovery_report['revision'],
                                'sha256': discovery_report['session_sha256']})
    if not state_errors:
        inputs = state['context']['inputs']
        if any(not any(all(item.get(key) == value for key, value in required.items())
                       for item in inputs) for required in required_inputs):
            block('review_context_not_bound', 'Bind required_inputs and obtain a new current-context review; copying hashes creates no acceptance.')
    records = []
    if not state_errors:
        records = workflow.recall_records(state)
        # Every declared local catalog version must still match, including
        # context-only references, unused entries and superseded record sources.
        used = {r['source_id'] for record in records for r in record['source_refs']}
        for source in sorted(state['sources'], key=lambda item: item['id']):
            sid, uri = source['id'], source['uri']
            kind = 'recalled_source' if sid in used else 'declared_source'
            try:
                path = local_source_path(root, uri)
            except (OSError, RuntimeError, ValueError, UnicodeError) as exc:
                block('unreadable_' + kind, str(exc))
                continue
            if path is None:
                unverified_sources.append({'id': sid, 'uri': uri, 'reason': 'external_uri_not_fetched'})
            else:
                bind(path, source['sha256'], kind, source_id=sid, uri=uri)

    decision = workflow.decide(state, quality_report, discovery_report)
    if decision['status'] not in ('continue', 'noop') and decision.get('reason') != 'verified_completion_claim':
        block('workflow_' + decision['status'], decision['reason'])
    return {'authority': 'advisory_only', 'status': 'invalid' if errors else 'blocked' if blockers else 'consistent_recorded_context',
            'synthetic': markers[0], 'errors': errors, 'blockers': blockers, 'bindings': bindings,
            'required_inputs': required_inputs,
            'review_scope': 'legacy_inspection_not_ready' if legacy_scope else 'external_frontier' if discovery_state is not None else 'synthetic_registered_comparisons' if not real_context else 'discovery_required',
            'discovery': discovery_report,
            'contest_depth': depth_report, 'graph_paths': graph_report, 'semantic_review': semantic_report, 'workflow': decision,
            'quality': quality_report,
            'selective_review': quality_report.get('selective_review') if quality_report else None,
            'recall': {'record_ids': [r['id'] for r in records], 'warnings': state_warnings},
            'unverified_sources': unverified_sources,
            'limits': ['No work, review, state update, publication or scheduling is executed.',
                       'Matching bytes and declarations do not establish semantic adequacy, consent, independent judgment or learner outcomes.',
                       'Declared local provenance and every local source catalog entry are checked; external source truth, pathless manifests and omitted dependencies remain unverified.']}


def summary(report):
    """One operator view. Keep the full evidence available through the original CLI."""
    def fields(row, *keys):
        return {key: row[key] for key in keys if key in row}

    result = fields(report, 'authority', 'status', 'synthetic', 'review_scope', 'errors', 'blockers',
                    'unverified_sources', 'recall', 'limits', 'required_inputs')
    result['view'] = 'summary'
    result['bindings_checked'] = len(report.get('bindings', []))
    result['failed_bindings'] = [item for item in report.get('bindings', []) if not item['matched']]
    for key in ('contest_depth', 'graph_paths', 'semantic_review'):
        row = report.get(key) or {}
        if row:
            result[key] = fields(row, 'status', 'errors', 'findings', 'warnings', 'gaps')
            result[key]['count'] = len(row.get('comparisons', row.get('paths', [])))
    if report.get('workflow'):
        result['workflow'] = fields(report['workflow'], 'status', 'reason', 'warnings', 'errors',
                                    'verification', 'context_fingerprint', 'operator_reason')
    if report.get('discovery'):
        result['discovery'] = fields(report['discovery'], 'status', 'next_action', 'queue', 'blockers',
                                     'ready_for_review', 'session_sha256')
    quality = report.get('quality')
    if quality:
        result['quality'] = fields(quality, 'status', 'ready_for_review', 'artifact_sha256',
                                   'bundle_sha256', 'specification_sha256', 'evaluator_sha256')
        result['quality']['checks'] = [fields(c, 'id', 'status') for c in quality.get('checks', [])]
        result['quality']['findings'] = [fields(f, 'criterion_id', 'status', 'objects', 'severity')
                                         for f in quality.get('findings', [])]
        selective = quality.get('selective_review') or {}
        entries = selective.get('review_freshness', [])
        result['selective_review'] = {
            'review_count': len(entries),
            'stale_review_ids': selective.get('stale_review_ids', []),
            'attention': [fields(x, 'review_id', 'object_id', 'criterion_id', 'status', 'binding_status',
                                 'action', 'change_classification') for x in entries
                          if x['status'] != 'current' or x.get('binding_status') != 'bound']}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--summary', action='store_true', help='Show decisions, gaps and input identities once')
    parser.add_argument('--evidence-dir', help='Directory of depth, graph, paths, semantic, quality, discovery and workflow JSON files')
    for name in ('depth', 'graph', 'state'):
        parser.add_argument('--' + name)
    parser.add_argument('--paths', help='Missing declaration is reported as a graph gap')
    parser.add_argument('--quality')
    parser.add_argument('--discovery', help='Replayable external requirement discovery session; required for real readiness')
    parser.add_argument('--legacy-scope', action='store_true', help='Inspect historical comparisons only; always blocks readiness')
    parser.add_argument('--semantic-review', help='Current content review of each declared graph path')
    args = parser.parse_args(argv)
    if args.evidence_dir:
        for name in ('depth', 'graph', 'paths', 'semantic_review', 'quality', 'discovery', 'state'):
            base = {'state': 'workflow', 'semantic_review': 'semantic'}.get(name, name)
            if getattr(args, name) is None:
                setattr(args, name, str(Path(args.evidence_dir) / (base + '.json')))
    elif not (args.depth and args.graph and args.state):
        parser.error('Supply --depth, --graph and --state, or --evidence-dir')
    try:
        root = args.root.resolve()
        read = lambda name: load(local_file(root, name))
        report = preflight(root, read(args.depth), read(args.graph), read(args.paths) if args.paths else {},
                           read(args.state), read(args.quality) if args.quality else None,
                           read(args.semantic_review) if args.semantic_review else None,
                           read(args.discovery) if args.discovery else None, args.legacy_scope)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, UnicodeError, RecursionError, OverflowError) as exc:
        report = {'authority': 'advisory_only', 'status': 'invalid', 'errors': [str(exc)]}
    print(json.dumps(summary(report) if args.summary else report, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False))
    return 2 if report['status'] == 'invalid' else 1 if report['status'] == 'blocked' else 0


if __name__ == '__main__':
    raise SystemExit(main())
