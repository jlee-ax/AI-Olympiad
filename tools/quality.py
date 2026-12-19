#!/usr/bin/env python3
"""Inspect concrete KOAI criteria and select bounded work; never execute workers."""
import argparse
from bisect import bisect_left, bisect_right
import copy
import hashlib
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = 'skills/references/criteria.json'
CONTRACT = 'curriculum/contract.json'
UNIT_SPECIFICATIONS = 'skills/koai-evaluate/references/unit-specifications.json'
THEORY_SPECIFICATION = 'skills/koai-evaluate/references/theory-explanation.json'
ORACLE_KINDS = {'axis_mean', 'binary_metrics', 'binary_score_trace', 'weighted_sum', 'split_fit'}
REVIEW_CRITERIA = {'K02', 'K04', 'K05', 'K06', 'K09', 'K16'}
PLAN_CONTEXT = '#plan-context'
STATES = {'passed', 'failed', 'uncertain', 'not_run'}
TIERS = {'critical': 0, 'major': 1, 'moderate': 2, 'minor': 3}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_file(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError('File references must be nonempty relative paths')
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError('File reference is outside the root or not a regular file: ' + ascii(name))
    return path


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + ascii(key))
        result[key] = value
    return result


def clean_json(value):
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            item.encode('utf-8')
        elif type(item) is float and not math.isfinite(item):
            raise ValueError('Non-finite JSON number')
        elif isinstance(item, dict):
            stack.extend(item.keys())
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)


def load(path):
    value = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=_pairs,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite JSON number')))
    clean_json(value)
    return value


class PlanParser(HTMLParser):
    """Extract table row regions, retaining cells, attributes and link targets."""
    def __init__(self):
        super().__init__()
        self.rows = {}
        self.context_rows = []
        self.outside_content = []
        self.ignored_content = 0
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('style', 'script'):
            self.ignored_content += 1
        if self.row is None and not self.ignored_content and tag not in (
                'html', 'head', 'body', 'main', 'div', 'table', 'thead', 'tbody', 'tfoot',
                'tr', 'colgroup', 'col', 'meta', 'link', 'title'):
            self.outside_content.append(self.get_starttag_text())
        if tag == 'tr':
            self.row = {'attrs': attrs, 'cells': [], 'links': [], 'markup': []}
        if self.row is not None:
            self.row['markup'].append(self.get_starttag_text())
        if tag in ('th', 'td') and self.row is not None:
            self.cell = []
        if tag == 'a' and self.row is not None:
            self.row['links'].append(attrs.get('href', ''))

    def handle_data(self, text):
        if self.row is None and not self.ignored_content and text.strip():
            self.outside_content.append(' '.join(text.split()))
        if self.row is not None:
            self.row['markup'].append(text)
        if self.cell is not None:
            self.cell.append(text)

    def handle_endtag(self, tag):
        if self.row is None and not self.ignored_content and tag not in (
                'html', 'head', 'body', 'main', 'div', 'table', 'thead', 'tbody', 'tfoot',
                'tr', 'colgroup', 'col', 'meta', 'link', 'title'):
            self.outside_content.append('</' + tag + '>')
        if tag in ('style', 'script'):
            self.ignored_content = max(0, self.ignored_content - 1)
        if self.row is not None:
            self.row['markup'].append('</' + tag + '>')
        if tag in ('th', 'td') and self.cell is not None and self.row is not None:
            self.row['cells'].append(' '.join(''.join(self.cell).split()))
            self.cell = None
        if tag == 'tr' and self.row is not None:
            identifier = self.row['attrs'].get('id')
            if identifier:
                if identifier in self.rows:
                    raise ValueError('Duplicate HTML row ID: ' + identifier)
                self.rows[identifier] = self.row
            else:
                self.context_rows.append(self.row)
            self.row = None


def _parse_html(path):
    parser = PlanParser()
    parser.feed(path.read_text(encoding='utf-8'))
    return parser


def regions(path, *, _html=None):
    if path.suffix.lower() == '.html':
        parser = _html or _parse_html(path)
        result = {'#' + key: digest(value) for key, value in parser.rows.items()}
        if PLAN_CONTEXT in result:
            raise ValueError('HTML row ID reserves plan-context for unnumbered plan rows')
        result[PLAN_CONTEXT] = digest({'unnumbered_rows': parser.context_rows,
                                       'outside_content': parser.outside_content})
        return result
    if path.suffix.lower() == '.ipynb':
        data = load(path)
        cells = data.get('cells', [])
        result = {}
        for cell in cells:
            cid = cell.get('id')
            if not cid:
                continue
            if 'cell:' + cid in result:
                raise ValueError('Duplicate notebook cell ID')
            outputs = cell.get('outputs', [])
            if not isinstance(outputs, list) or any(not isinstance(x, dict) for x in outputs):
                raise ValueError('Notebook outputs must be object arrays')
            displayed = [{key: value for key, value in output.items() if key != 'execution_count'} for output in outputs]
            result['cell:' + cid] = digest({'cell_type': cell['cell_type'], 'source': cell['source'],
                                         'attachments': cell.get('attachments', {}), 'outputs': displayed})
        return result
    return {'file': file_digest(path)}


def baseline(root=ROOT):
    return read_plan(root)[0]


def read_plan(root=ROOT, *, _files=None):
    """Return the baseline report and its exact inputs for a weekly brief."""
    files = _files or _EvaluationFiles(root)
    contract = files.read(CONTRACT, load)
    name = contract['baseline']['path']
    parser = files.read(name, _parse_html)
    errors = []
    if files.read(name) != contract['baseline']['sha256']:
        errors.append('Student HTML does not match the pinned baseline')
    if contract['competition_year'] != 2027 or contract['division'] != 'middle_school':
        errors.append('Competition target differs from the recorded governing baseline')
    if contract['class_minutes'] != 120 or len(contract['weeks']) != 10:
        errors.append('Expected ten 120-minute class meetings')
    expected_week_ids = {'week-' + str(n) for n in range(1, 11)}
    actual_week_ids = {key for key in parser.rows if key.startswith('week-')}
    if actual_week_ids != expected_week_ids:
        errors.append('Missing or unexpected week row IDs')
    actual_scope_ids = {key for key in parser.rows if key.startswith('scope-')}
    expected_scope_ids = {'scope-' + f'{n:02}' for n in range(1, 61)}
    if actual_scope_ids != expected_scope_ids:
        errors.append('Expected exactly the 60 numbered scope rows')
    if {t['id'] for t in contract['topics']} != {'KOAI-' + f'{n:02}' for n in range(1, 61)} or len(contract['topics']) != 60:
        errors.append('Curriculum contract must retain all 60 unique topic IDs')
    weeks = []
    for item in contract['weeks']:
        row = parser.rows.get('week-' + str(item['week']))
        if row is None:
            continue
        attrs = row['attrs']
        values = [int(attrs['data-' + key + '-minutes']) for key in ('theory', 'noncoding', 'coding')]
        expected = [item[key + '_minutes'] for key in ('theory', 'noncoding', 'coding')]
        # Compare visible top-level activity times, not only decorative data attributes.
        text = row['cells'][1]
        visible = []
        for label in ('\uc774\ub860', '\ube44\ucf54\ub529', '\ucf54\ub529'):
            match = re.search(r'(?<![\uac00-\ud7a3])' + label + r'\s+(\d+)\ubd84', text)
            visible.append(int(match.group(1)) if match else None)
        if values != expected or sum(values) != 120 or visible != values:
            errors.append('Class allocation mismatch at week ' + str(item['week']))
        if item['written_minutes_within_noncoding'] != 10 or values[1] < 10:
            errors.append('Written practice must remain inside noncoding time')
        outside = [int(attrs['data-self-' + key + '-hours']) for key in ('min', 'max')]
        if outside != item['required_self_study_hours'] or outside[0] > outside[1]:
            errors.append('Outside-work allocation mismatch at week ' + str(item['week']))
        weeks.append({'week': item['week'], 'class_minutes': sum(values), 'required_self_study_hours': outside})
    for topic in contract['topics']:
        row = parser.rows.get(topic['plan_locator'].lstrip('#'))
        if row is None or len(row['cells']) < 5:
            errors.append('Missing scope region for ' + topic['id'])
            continue
        flags = [bool(re.search('\uc774\ub860 O', row['cells'][2])), bool(re.search('\uc2e4\uc804 O', row['cells'][3]))]
        if flags != [topic['theory'], topic['practical']]:
            errors.append('Theory/practical flag mismatch: ' + topic['id'])
        scheduled = sorted({int(link.rsplit('-', 1)[1]) for link in row['links'] if link.startswith('#week-')})
        if scheduled != topic['scheduled_weeks'] or not scheduled:
            errors.append('Placement mismatch: ' + topic['id'])
    report = {'authority': 'advisory_only', 'status': 'failed' if errors else 'passed',
              'errors': errors, 'baseline_sha256': files.read(name), 'weeks': weeks,
              'topic_count': len(contract['topics']), 'coverage': 'scheduled_only'}
    if _files is None:
        files.verify()
    return report, contract, parser.rows


def closure(bundle, identifier):
    nodes = {node['id']: node for node in bundle['dependencies']}
    seen, queue = set(), [identifier]
    while queue:
        current = queue.pop()
        if current in seen:
            continue
        if current not in nodes:
            raise ValueError('Missing dependency node: ' + ascii(current))
        seen.add(current)
        queue.extend(nodes[current]['depends_on'])
    return [nodes[key] for key in sorted(seen)]


def impact(bundle, changed):
    nodes = {node['id']: node for node in bundle['dependencies']}
    unknown = sorted(set(changed) - nodes.keys())
    if unknown:
        raise ValueError('Unknown changed node IDs: ' + ', '.join(unknown))
    affected = set(changed)
    while True:
        more = {node['id'] for node in nodes.values() if set(node['depends_on']) & affected}
        if more <= affected:
            break
        affected |= more
    return {'changed': sorted(set(changed)), 'affected': sorted(affected),
            'unaffected': sorted(nodes.keys() - affected),
            'limit': 'Only declared dependency edges are covered; no file is modified.'}


def validate(bundle):
    clean_json(bundle)
    if not isinstance(bundle, dict) or bundle.get('schema_version') != 1:
        raise ValueError('Expected quality bundle schema_version 1')
    if type(bundle.get('synthetic')) is not bool:
        raise ValueError('synthetic must be boolean')
    for key in ('revision', 'author_id'):
        if not isinstance(bundle.get(key), str) or not bundle[key].strip():
            raise ValueError(key + ' must be a nonempty string')
    for key in ('artifact', 'target', 'policy', 'checkpoint', 'budget'):
        if not isinstance(bundle.get(key), dict):
            raise ValueError(key + ' must be an object')
    for key in ('units', 'claims', 'source_reads', 'research_cycles', 'dependencies',
                'reviews', 'candidates', 'attempts', 'lesson_allocations'):
        if not isinstance(bundle.get(key), list) or any(not isinstance(x, dict) for x in bundle[key]):
            raise ValueError(key + ' must be an object array')
    manifest = bundle['artifact']
    for key in ('id', 'revision', 'path'):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise ValueError('artifact.' + key + ' must be a nonempty string')
    if not re.fullmatch('[0-9a-f]{64}', manifest.get('sha256', '')):
        raise ValueError('artifact.sha256 must be a lowercase SHA256 digest')
    if type(bundle['schema_version']) is not int:
        raise ValueError('schema_version must be integer')
    if bundle['target'].get('coverage_claim') not in ('selected_scope', 'full_syllabus'):
        raise ValueError('Unknown coverage claim')
    if not isinstance(bundle['target'].get('objective_ids'), list) or not bundle['target']['objective_ids']:
        raise ValueError('target.objective_ids must be a nonempty list')
    if any(not isinstance(x, str) or not x for x in bundle['target']['objective_ids']) or len(set(bundle['target']['objective_ids'])) != len(bundle['target']['objective_ids']):
        raise ValueError('Objective IDs must be unique nonempty strings')
    for key in ('max_attempts', 'max_elapsed_minutes', 'max_no_progress'):
        value = bundle['budget'].get(key)
        if value is not None and (type(value) is not int or value <= 0):
            raise ValueError('Budget limits must be null or positive integers')
    if type(bundle['policy'].get('stop_requested')) is not bool:
        raise ValueError('stop_requested must be boolean')
    for key in ('agreed',):
        if type(bundle['policy'].get(key)) is not bool:
            raise ValueError('policy.' + key + ' must be boolean')
    homework_cap = bundle['policy'].get('maximum_required_homework_minutes')
    if homework_cap is not None and (type(homework_cap) is not int or homework_cap < 0):
        raise ValueError('The weekly required-homework cap must be null or a nonnegative integer')
    for key in ('minutes_since', 'elapsed_total', 'no_progress_count'):
        if type(bundle['checkpoint'].get(key)) is not int or bundle['checkpoint'][key] < 0:
            raise ValueError('checkpoint counters must be nonnegative integers')
    for collection in ('units', 'claims', 'source_reads', 'research_cycles', 'dependencies', 'reviews', 'candidates'):
        ids = [x.get('id') for x in bundle[collection]]
        if any(not isinstance(x, str) or not x for x in ids) or len(ids) != len(set(ids)):
            raise ValueError(collection + ': IDs must be unique nonempty strings')
    for node in bundle['dependencies']:
        if not isinstance(node.get('depends_on'), list) or any(not isinstance(x, str) for x in node['depends_on']):
            raise ValueError('depends_on must be a string array')
        if not isinstance(node.get('revision'), str) or not re.fullmatch('[0-9a-f]{64}', node.get('sha256', '')):
            raise ValueError('Dependency nodes need revision and digest')
        if 'path' in node and (not isinstance(node['path'], str) or not node['path'].strip()):
            raise ValueError('Dependency path must be a nonempty string')
        if 'locators' in node and (not node.get('path') or not isinstance(node['locators'], list) or
                not node['locators'] or any(not isinstance(x, str) or not x for x in node['locators']) or
                len(set(node['locators'])) != len(node['locators'])):
            raise ValueError('Scoped dependencies need path and unique nonempty locators')
        closure(bundle, node['id'])
    unit_ids = {x['id'] for x in bundle['units']}
    claim_ids = {x['id'] for x in bundle['claims']}
    if unit_ids & claim_ids:
        raise ValueError('Unit and claim IDs must be distinct')
    for unit in bundle['units']:
        for key in ('syllabus_ids', 'concept_ids', 'prerequisites', 'claim_ids'):
            if not isinstance(unit.get(key), list):
                raise ValueError('Unit ' + key + ' must be an array')
        if not isinstance(unit.get('chain'), dict) or not isinstance(unit.get('execution'), dict):
            raise ValueError('Unit chain and execution must be objects')
        if any(x not in claim_ids for x in unit['claim_ids']):
            raise ValueError('Unit refers to an unknown claim')
        if not isinstance(unit.get('explanation_regions', {}), dict):
            raise ValueError('explanation_regions must map theory-check IDs to artifact locators')
        explanation_checks = unit.get('explanation_checks')
        if explanation_checks is not None and (not isinstance(explanation_checks, list) or any(not isinstance(x, str) or not x for x in explanation_checks) or len(set(explanation_checks)) != len(explanation_checks)):
            raise ValueError('Unit explanation_checks must be unique nonempty check IDs')
        declared = unit.get('oracle_kinds')
        if declared is not None and (not isinstance(declared, list) or any(not isinstance(x, str) or x not in ORACLE_KINDS for x in declared) or len(set(declared)) != len(declared)):
            raise ValueError('Unit oracle_kinds must be unique supported reference kinds')
        if 'plan_dependency_ids' in unit and (not isinstance(unit['plan_dependency_ids'], list) or
                any(not isinstance(x, str) or not x for x in unit['plan_dependency_ids']) or
                len(set(unit['plan_dependency_ids'])) != len(unit['plan_dependency_ids'])):
            raise ValueError('plan_dependency_ids must be unique nonempty node IDs')
        closure(bundle, unit['id'])
    for claim in bundle['claims']:
        if not isinstance(claim.get('statement'), str) or not claim['statement'].strip() or not isinstance(claim.get('source_ids'), list) or not isinstance(claim.get('assumptions'), list) or not claim.get('domain') or not claim.get('quantity'):
            raise ValueError('Claim needs statement and source_ids')
        ancestors = {x['id'] for x in closure(bundle, claim['id'])}
        if not set(claim['source_ids']) <= ancestors:
            raise ValueError('Every cited source must be a declared claim dependency')
    for unit in bundle['units']:
        if not set(unit['claim_ids']) <= {x['id'] for x in closure(bundle, unit['id'])}:
            raise ValueError('Every used claim must be a declared unit dependency')
    for review in bundle['reviews']:
        if review.get('status') not in STATES or not isinstance(review.get('evidence'), list):
            raise ValueError('Review needs a known status and evidence array')
    for candidate in bundle['candidates']:
        if candidate.get('severity') not in TIERS or candidate.get('confidence') not in ('confirmed', 'unresolved'):
            raise ValueError('Candidate needs a defined severity and confidence')
        for key in ('object_id', 'criterion_id', 'hypothesis', 'action'):
            if not isinstance(candidate.get(key), str) or not candidate[key].strip():
                raise ValueError('Candidate ' + key + ' must be a nonempty string')
        closure(bundle, candidate['object_id'])
    return bundle


def design_locators(unit):
    for prerequisite in unit.get('prerequisites', []):
        route = prerequisite.get('support_before_use') or {}
        for field in ('locator', 'first_use'):
            if isinstance(route.get(field), str):
                yield route[field]


class _EvaluationFiles:
    """Share parsed, read-only inputs within one evaluation. Never reuse verdicts across calls."""

    def __init__(self, root):
        self.root = root
        self.pins = {}
        self.parsed = {}

    def read(self, name, parser=file_digest):
        if not isinstance(name, str):
            raise ValueError('File references must be relative paths')
        if name not in self.pins:
            path = safe_file(self.root, name)
            self.pins[name] = (path, file_digest(path))
        path, digest = self.pins[name]
        if parser is file_digest:
            return digest
        key = path, parser
        if key not in self.parsed:
            if parser is regions and path.suffix.lower() == '.html':
                self.parsed[key] = parser(path, _html=self.read(name, _parse_html))
            else:
                self.parsed[key] = parser(path)
        return self.parsed[key]

    def verify(self):
        # Check bytes and resolution, even for same-length edits or preserved mtimes.
        for name, (path, digest) in self.pins.items():
            current = safe_file(self.root, name)
            if current != path or file_digest(current) != digest:
                raise ValueError('Input changed during evaluation: ' + name)


def object_fingerprint(bundle, criterion_id, object_id, root=ROOT, *, _files=None):
    files = _files or _EvaluationFiles(root)
    catalog = files.read(CATALOG, load)
    criterion = next((x for x in catalog['criteria'] if x['id'] == criterion_id), None)
    if criterion is None:
        raise ValueError('Unknown criterion: ' + ascii(criterion_id))
    objects = {x['id']: x for x in bundle['units'] + bundle['claims']}
    obj = objects.get(object_id)
    if obj is None:
        raise ValueError('Unknown assessed object: ' + ascii(object_id))
    actual_regions = files.read(bundle['artifact']['path'], regions)
    locator = obj.get('locator', 'file')
    if locator not in actual_regions:
        raise ValueError('Object locator not found in artifact: ' + ascii(locator))
    # Bind the actual regions of this object and declared upstream objects. Node
    # digests alone cannot detect an edited cell whose manifest was not refreshed.
    blueprints = {x['id']: x for x in files.read(UNIT_SPECIFICATIONS, load)['units']}
    dependencies = closure(bundle, object_id)
    bound_objects = {}
    bound_dependencies = []
    for node in dependencies:
        binding = copy.deepcopy(node)
        if 'path' in node:
            if 'locators' in node:
                available = files.read(node['path'], regions)
                missing = sorted(set(node['locators']) - available.keys())
                if missing:
                    raise ValueError('Dependency locators not found: ' + node['id'] + ': ' + ', '.join(missing))
                # A scoped node's whole-file pin/revision is provenance only.
                # Rebinding it must not invalidate unchanged selected regions.
                binding.pop('sha256', None)
                binding.pop('revision', None)
                binding['actual_regions'] = {key: available[key] for key in sorted(node['locators'])}
            else:
                binding['actual_file_sha256'] = files.read(node['path'])
        bound_dependencies.append(binding)
        dependent = objects.get(node['id'])
        if dependent is None:
            continue
        projection = copy.deepcopy(dependent)
        if criterion_id != 'K08':
            projection.pop('execution', None)
        projection.pop('calibration', None)
        for prerequisite in projection.get('prerequisites', []):
            for legacy_field in ('observed', 'help', 'status', 'evidence'):
                prerequisite.pop(legacy_field, None)
        locators = {dependent.get('locator', 'file'), *design_locators(dependent)}
        for role in dependent.get('chain', {}).values():
            if isinstance(role, dict) and isinstance(role.get('locator'), str):
                locators.add(role['locator'])
        for locations in dependent.get('explanation_regions', {}).values():
            if isinstance(locations, list):
                locators.update(x for x in locations if isinstance(x, str))
        bound_objects[node['id']] = {
            'object': projection,
            'regions': {location: actual_regions.get(location) for location in sorted(locators)},
            'unit_specification': blueprints.get(node['id']),
        }
    stable_read_keys = ('id', 'kind', 'url', 'version', 'extent', 'locator', 'finding', 'limitation', 'method', 'result', 'content_sha256')
    theory_rubric = files.read(THEORY_SPECIFICATION, load) if criterion_id == 'K16' else None
    return digest({'criterion': criterion, 'objects': bound_objects, 'theory_rubric': theory_rubric,
                   'dependencies': bound_dependencies,
                   'source_reads': sorted(({key: x[key] for key in stable_read_keys if key in x} for x in bundle['source_reads'] if x['id'] in {n['id'] for n in dependencies}), key=lambda x: x['id']),
                   'target': {key: bundle['target'].get(key) for key in ('competition_year', 'division')}})


def _evidence(items, root, *, _files=None):
    files = _files or _EvaluationFiles(root)
    if not items:
        return False
    for item in items:
        if not isinstance(item, dict) or not all(isinstance(item.get(key), str) and bool(item[key].strip()) for key in ('locator', 'observation')):
            return False
        if 'path' in item:
            try:
                if not item.get('sha256') or files.read(item['path']) != item['sha256']:
                    return False
            except (OSError, ValueError, UnicodeError):
                return False
    return True


def plan_bindings(bundle, object_id, root=ROOT, *, _files=None):
    """Check explicit plan coverage; missing edges are tasks, never inferred edges."""
    unit = next((x for x in bundle['units'] if x['id'] == object_id), None)
    if unit is None:
        return {'required': False, 'issues': [], 'scope_fingerprint': None}
    files = _files or _EvaluationFiles(root)
    contract = files.read(CONTRACT, load)
    nodes = {node['id']: node for node in closure(bundle, object_id)}
    declared = unit.get('plan_dependency_ids', [])
    required = {PLAN_CONTEXT, '#week-' + str(unit.get('week'))}
    continuation = unit.get('continuation') or {}
    if unit.get('stage') == 'foundation' and isinstance(continuation.get('plan_locator'), str):
        required.add(continuation['plan_locator'])
    topics = {item['id']: item for item in contract['topics']}
    required.update(topics[key]['plan_locator'] for key in unit['syllabus_ids'] if key in topics)
    covered, issues, scope = set(), [], []
    if not declared:
        issues.append({'code': 'plan_dependencies_undeclared',
                       'detail': 'Declare the reviewed plan regions and dependency edges; content impact is unassessed.'})
    for identifier in declared:
        node = nodes.get(identifier)
        if node is None:
            issues.append({'code': 'plan_dependency_not_connected', 'node_id': identifier})
            continue
        if node.get('path') != contract['baseline']['path'] or not node.get('locators'):
            issues.append({'code': 'plan_dependency_unbound', 'node_id': identifier,
                           'detail': 'Bind the governing plan path and explicit region locators.'})
            continue
        covered.update(node['locators'])
        scope.append({'id': identifier, 'path': node['path'], 'locators': sorted(node['locators']),
                      'depends_on': sorted(node['depends_on'])})
    missing = sorted(required - covered)
    if missing:
        issues.append({'code': 'plan_regions_uncovered', 'locators': missing})
    fingerprint = digest({'object_id': object_id, 'required_plan_regions': sorted(required),
                          'declared': sorted(declared), 'nodes': sorted(scope, key=lambda x: x['id'])})
    return {'required': True, 'issues': issues, 'scope_fingerprint': fingerprint,
            'path': contract['baseline']['path'], 'nodes': sorted(scope, key=lambda x: x['id']),
            'required_locators': sorted(required), 'covered_locators': sorted(covered)}


def context_bindings(bundle, object_id, root=ROOT, *, _files=None):
    """Inspectable live bindings; a capture is not a review or approval."""
    objects = {item['id']: item for item in bundle['units'] + bundle['claims']}
    artifact = bundle['artifact']['path']
    files = _files or _EvaluationFiles(root)
    actual = files.read(artifact, regions)
    result = []
    reads = {item['id']: item for item in bundle['source_reads']}
    stable_read_keys = ('id', 'kind', 'url', 'version', 'extent', 'locator', 'finding', 'limitation', 'method', 'result', 'content_sha256')
    for node in closure(bundle, object_id):
        if node['id'] in reads:
            reading = reads[node['id']]
            result.append({'id': 'source_read:' + node['id'], 'kind': 'source_read',
                           'node_id': node['id'], 'url': reading.get('url'), 'locator': reading.get('locator'),
                           'sha256': digest({key: reading[key] for key in stable_read_keys if key in reading})})
        if node.get('path'):
            error = None
            try:
                values = files.read(node['path'], regions) if 'locators' in node else {'file': files.read(node['path'])}
            except (OSError, ValueError, UnicodeError) as exc:
                values, error = {}, str(exc)
            for locator in sorted(node.get('locators', ['file'])):
                item = {'id': 'dependency:' + node['id'] + ':' + locator,
                        'kind': 'dependency', 'node_id': node['id'], 'path': node['path'],
                        'locator': locator, 'sha256': values.get(locator)}
                if item['sha256'] is None:
                    item['error'] = error or 'Declared dependency locator not found'
                result.append(item)
        obj = objects.get(node['id'])
        if obj is None:
            continue
        locators = {obj.get('locator', 'file'), *design_locators(obj)}
        locators.update(role['locator'] for role in obj.get('chain', {}).values()
                        if isinstance(role, dict) and isinstance(role.get('locator'), str))
        for locations in obj.get('explanation_regions', {}).values():
            if isinstance(locations, list):
                locators.update(x for x in locations if isinstance(x, str))
        for locator in sorted(locators):
            item = {'id': 'artifact:' + node['id'] + ':' + locator,
                    'kind': 'artifact', 'object_id': node['id'], 'path': artifact,
                    'locator': locator, 'sha256': actual.get(locator)}
            if item['sha256'] is None:
                item['error'] = 'Declared artifact locator not found'
            result.append(item)
    return sorted(result, key=lambda x: x['id'])


def review_freshness(bundle, review, root=ROOT, *, _files=None):
    """Separate detected changes from legacy binding/impact-confirmation work."""
    _files = _files or _EvaluationFiles(root)
    binding = plan_bindings(bundle, review['object_id'], root, _files=_files)
    reasons = []
    try:
        context_changed = review.get('context_fingerprint') != object_fingerprint(
            bundle, review['criterion_id'], review['object_id'], root, _files=_files)
    except (OSError, ValueError, UnicodeError) as exc:
        context_changed = True
        reasons.append({'code': 'context_unreadable', 'detail': str(exc)})
    if context_changed:
        reasons.append({'code': 'context_fingerprint_mismatch',
                        'detail': 'Current context differs; a legacy scope change requires impact confirmation before classifying content impact.'})
    try:
        current_bindings = context_bindings(bundle, review['object_id'], root, _files=_files)
    except (OSError, ValueError, UnicodeError) as exc:
        current_bindings = []
        reasons.append({'code': 'bindings_unreadable', 'detail': str(exc)})
    unreadable_bindings = [item for item in current_bindings if item.get('error')]
    if unreadable_bindings:
        reasons.append({'code': 'bindings_unreadable', 'bindings': unreadable_bindings})
    previous = review.get('context_bindings')
    changes = []
    if isinstance(previous, list) and all(isinstance(item, dict) and isinstance(item.get('id'), str) for item in previous):
        old, new = ({item['id']: item for item in values} for values in (previous, current_bindings))
        changes = [{'binding_id': key, 'before': old.get(key), 'after': new.get(key)}
                   for key in sorted(old.keys() | new.keys()) if old.get(key) != new.get(key)]
    evidence_groups = [('evidence', review.get('evidence', []))]
    subchecks = review.get('subchecks', {})
    if isinstance(subchecks, dict):
        evidence_groups.extend(('subchecks.' + key + '.evidence', value.get('evidence', []))
                               for key, value in subchecks.items() if isinstance(value, dict))
    for location, items in evidence_groups:
        try:
            supported = _evidence(items, root, _files=_files)
        except (OSError, ValueError, UnicodeError):
            supported = False
        supplied_local = any(isinstance(item, dict) and 'path' in item for item in items) if isinstance(items, list) else False
        if not supported and (review.get('status') == 'passed' or supplied_local):
            details = []
            for item in items if isinstance(items, list) else []:
                if not isinstance(item, dict) or 'path' not in item:
                    continue
                try:
                    actual = _files.read(item['path'])
                except (OSError, ValueError, UnicodeError):
                    actual = None
                if item.get('sha256') != actual or actual is None:
                    details.append({'path': item['path'], 'expected_sha256': item.get('sha256'), 'actual_sha256': actual})
            reasons.append({'code': 'evidence_missing_or_changed', 'location': location, 'bindings': details})
    # A legacy review has not acknowledged newly declared plan coverage. Do not
    # call a hash-format/binding migration a demonstrated content change.
    unconfirmed = (binding['required'] and not binding['issues'] and
                   review.get('dependency_scope_fingerprint') != binding['scope_fingerprint'])
    binding_status = 'binding_required' if binding['issues'] else 'impact_confirmation_required' if unconfirmed else 'bound'
    known_evidence_change = any(item['code'] == 'evidence_missing_or_changed' for item in reasons)
    # A new binding can add entries without proving a prior content change.
    # A changed value of an already recorded binding is a separate known drift.
    known_bound_change = any(item['before'] is not None and item['after'] is not None and
                             item['before'].get('sha256') != item['after'].get('sha256') for item in changes)
    if known_evidence_change or known_bound_change or unreadable_bindings:
        status, action = 'review_required', 'Re-review the changed binding or repair missing evidence; append the result and resolve any binding tasks.'
    elif binding['issues']:
        status, action = 'binding_required', 'Declare missing plan bindings and confirm their impact on this review.'
    elif unconfirmed:
        status, action = 'impact_confirmation_required', 'Append an independently reviewed impact confirmation or a new content review for the declared scope.'
    elif reasons:
        status, action = 'review_required', 'Re-review the affected context or repair missing evidence; append the result.'
    else:
        status, action = 'current', 'Reuse the recorded review within its declared scope.'
    return {'review_id': review['id'], 'criterion_id': review['criterion_id'],
            'object_id': review['object_id'], 'recorded_status': review['status'],
            'status': status, 'binding_status': binding_status, 'action': action,
            'context_changed': context_changed, 'reasons': reasons,
            'changed_bindings': changes, 'current_bindings': current_bindings,
            'binding_issues': binding['issues'], 'plan_bindings': binding,
            'change_classification': 'detected_change' if known_evidence_change or known_bound_change or unreadable_bindings else
                                     'unconfirmed_scope' if binding['issues'] or unconfirmed else 'detected_change' if reasons else 'unchanged'}


def _review(bundle, criterion, object_id, root, *, current=None):
    matches = [r for r in bundle['reviews'] if r.get('criterion_id') == criterion and r.get('object_id') == object_id]
    if not matches:
        return 'not_run'
    review = matches[-1]
    freshness = current(review) if current else review_freshness(bundle, review, root)
    if review['status'] == 'failed' and not freshness['context_changed']:
        return 'failed'
    if freshness['status'] != 'current':
        return 'uncertain'
    if review['status'] == 'passed' and review.get('reviewer_id') in (None, '', bundle['author_id']):
        return 'uncertain'
    return review['status']


# Local course supplement for bounded, deterministic classification reference checks.
# This branch evaluates declared numbers, never student code, source quality, or outcomes.
WEEK4_ORACLES = {
    'channel_rule', 'input_ceiling', 'logistic_loss', 'distance_vote',
    'gini_threshold', 'probability_vote', 'linear_margin', 'fold_means',
    'select_candidate', 'eligible_query', 'cost_comparison'
}
ORACLE_KINDS.update(WEEK4_ORACLES)


def classification_reference(spec):
    """Recompute explicit supervised-learning subproblems with independent arithmetic."""
    from fractions import Fraction
    from collections import Counter
    def must(ok):
        if not ok:
            raise ValueError('Invalid classification reference input')
    def number(x):
        return type(x) in (float, int) and math.isfinite(x)
    def valid(v):
        return isinstance(v, list) and v and all(number(x) for x in v)
    def matrix(a):
        return isinstance(a, list) and a and all(valid(v) and len(v) == len(a[0]) for v in a)
    def signs(y):
        return valid(y) and set(y) <= {-1, 1}
    def mean(values):
        return math.fsum(values) / len(values)

    kind = spec['kind']
    if kind == 'channel_rule':
        train, queries, truth = spec['training'], spec['validation'], spec['truth']
        must(matrix(train) and len(train[0]) == 3 and matrix(queries) and len(queries[0]) == 2)
        must(all(r[2] in (-1, 0, 1) for r in train) and signs(truth) and len(queries) == len(truth))
        known = [row for row in train if row[2] != 0]
        must({r[2] for r in known} == {-1, 1})
        result = []
        for j in range(2):
            values = sorted({r[j] for r in known})
            must(len(values) > 1)
            options = []
            for i in range(1, len(values)):
                cut = (values[i-1] + values[i])/2
                for left in (-1, 1):
                    err = sum(y[2] != (left if y[j] <= cut else -left) for y in known)
                    options.append((err, cut, left))
            wrong, threshold, lower = min(options)
            predicted = [lower if row[j] <= threshold else -lower for row in queries]
            result.append([threshold, lower, sum(a == b for a, b in zip(predicted, truth)),
                           sum(a == -1 and b == 1 for a, b in zip(predicted, truth)),
                           sum(a == 1 and b == -1 for a, b in zip(predicted, truth))])
        return result
    if kind == 'input_ceiling':
        y, readings = spec['y'], spec['readings']
        must(signs(y) and isinstance(readings, list) and len(y) == len(readings))
        observed = [v for v in readings if v is not None]
        must(valid(observed))
        mu = mean(observed)
        result = []
        for flag in (False, True):
            counts = Counter(((x if x is not None else mu, flag and x is None), z)
                             for x, z in zip(readings, y))
            result.append(sum(max(counts[(x, -1)], counts[(x, 1)]) for x in {k[0] for k in counts}))
        return result
    if kind == 'logistic_loss':
        scores, y, cutoff = spec['z'], spec['y'], spec['threshold']
        must(valid(scores) and signs(y) and len(y) == len(scores) and number(cutoff) and 0 <= cutoff <= 1)
        result = []
        for z, label in zip(scores, y):
            p = (1.0 / (1.0 + math.exp(-z))) if z >= 0 else math.exp(z) / (1 + math.exp(z))
            # Stable softplus, even for confident incorrect predictions.
            loss = max(0.0, -label*z) + math.log1p(math.exp(-abs(z)))
            result.append([p, 1 if p >= cutoff else -1, loss])
        return result
    if kind == 'distance_vote':
        pts, ids, y, q, k = (spec[f] for f in ('X', 'ids', 'y', 'query', 'k'))
        must(matrix(pts) and valid(q) and len(pts[0]) == len(q))
        must(valid(ids) and len(set(ids)) == len(pts) == len(ids) == len(y) and signs(y))
        must(type(k) is int and 1 <= k <= len(y))
        ordered = sorted((sum((x-z)**2 for x, z in zip(row, q)), code, target)
                         for row, code, target in zip(pts, ids, y))
        return [[code for _, code, _ in ordered[:k]], 1 if sum(v[2] for v in ordered[:k]) > 0 else -1]
    if kind == 'gini_threshold':
        values, y, cuts = spec['x'], spec['y'], spec['cuts']
        must(valid(values) and signs(y) and len(values) == len(y) and valid(cuts))
        pairs = []
        for a in cuts:
            left = [s for x, s in zip(values, y) if x <= a]
            right = [s for x, s in zip(values, y) if x > a]
            must(left and right)
            impurity = sum(Fraction(2*g.count(-1)*g.count(1), len(g)*len(y)) for g in (left, right))
            pairs.append((impurity, a))
        best, cut = min(pairs)
        return [cut, float(best)]
    if kind == 'probability_vote':
        table = spec['p']
        must(matrix(table) and all(0 <= p <= 1 for row in table for p in row))
        def vote(vec):
            p = sum(Fraction(str(x)) for x in vec) / len(vec)
            return [float(p), 1 if p > Fraction(1, 2) else -1, 1 if sum(x > 0.5 for x in vec)*2 > len(vec) else -1]
        return [vote(col) for col in zip(*table)]
    if kind == 'linear_margin':
        pts, w, b, y = spec['X'], spec['w'], spec['b'], spec['y']
        must(matrix(pts) and valid(w) and len(w) == len(pts[0]) and number(b) and signs(y) and len(y) == len(pts))
        length = math.hypot(*w)
        must(length > 0)
        result = []
        for row, label in zip(pts, y):
            z = math.fsum(a*u for a, u in zip(w, row)) + b
            result.append([z, z/length, label*z/length, max(0, 1-label*z)])
        return result
    if kind == 'fold_means':
        names, obs, folds = spec['groups'], spec['readings'], spec['held_out']
        must(isinstance(names, list) and all(isinstance(n, str) and n for n in names) and len(obs) == len(names))
        must(isinstance(folds, list) and len(folds) > 1)
        must(all(isinstance(g, list) and g and all(isinstance(s, str) for s in g) for g in folds))
        must(sorted(name for group in folds for name in group) == sorted(set(names)))
        must(valid([v for v in obs if v is not None]))
        result = []
        for held in folds:
            train = [x for name, x in zip(names, obs) if name not in held and x is not None]
            must(train)
            mu = mean(train)
            result.append([mu, [mu if x is None else x for name, x in zip(names, obs) if name in held]])
        return result
    if kind == 'select_candidate':
        ks, scores, size = spec['ks'], spec['scores'], spec['train_sizes']
        must(valid(size) and all(type(v) is int and v > 0 for v in size))
        must(valid(ks) and all(type(k) is int and 1 <= k <= min(size) for k in ks))
        must(len(set(ks)) == len(ks) == len(scores) and matrix(scores) and len(scores[0]) == len(size))
        must(all(0 <= v <= 1 for row in scores for v in row))
        means = [sum(Fraction(str(v)) for v in row)/len(row) for row in scores]
        return [min(k for k, score in zip(ks, means) if score == max(means)), float(max(means)), len(size)*len(ks)+1]
    if kind == 'eligible_query':
        names, view, table, q, v = (spec[k] for k in ['ids','views','X','query','view'])
        must(valid(names) and len(set(names)) == len(names) == len(view) == len(table))
        must(all(isinstance(x, str) and x for x in view) and isinstance(v, str) and v)
        must(matrix(table) and valid(q) and len(q) == len(table[0]))
        weights = spec.get('weights', [1]*len(q))
        must(valid(weights) and len(weights) == len(q) and min(weights) > 0)
        usable = [(sum(t*(a-b)**2 for a,b,t in zip(row, q, weights)), code)
                  for row, direction, code in zip(table, view, names) if direction != v]
        must(usable)
        return min(usable)[1]
    if kind == 'cost_comparison':
        n, counts, costs = spec['n'], spec['errors'], spec['costs']
        must(type(n) is int and n > 0 and matrix(counts) and len(counts[0]) == 2)
        must(all(all(type(x) is int and x >= 0 for x in item) and sum(item) <= n for item in counts))
        must(valid(costs) and len(costs) == 2 and min(costs) >= 0)
        return [[n-fn-fp, fn*costs[0] + fp*costs[1]] for fn, fp in counts]
    raise ValueError('Unsupported classification reference')


def binary_score_trace(rows, thresholds):
    """Expose which records support a score. AUC gives ties half credit."""
    def numeric(value):
        return type(value) in (float, int) and math.isfinite(value)

    if not isinstance(rows, list) or not rows or not isinstance(thresholds, list) or not thresholds:
        raise ValueError('Supply scored rows and thresholds')
    if not all(numeric(t) for t in thresholds) or len(set(thresholds)) != len(thresholds):
        raise ValueError('Thresholds must be distinct finite numbers')
    scores = {}
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'].strip()
                or row['id'] in scores or type(row.get('label')) is not int or row['label'] not in (-1, 1)
                or not numeric(row.get('score'))):
            raise ValueError('Each row needs a unique string ID, a label of -1 or +1 and a finite score')
        scores[row['id']] = (row['label'], row['score'])
    positive = sorted(score for label, score in scores.values() if label == 1)
    negative = sorted(score for label, score in scores.values() if label == -1)
    pairs = len(positive) * len(negative)
    # Two wins per strict ordering and one per tie, with no thresholding.
    credit = sum(bisect_left(negative, x) + bisect_right(negative, x) for x in positive)
    decisions = []
    for t in thresholds:
        chosen = sorted(key for key, (_, score) in scores.items() if score >= t)
        tp = sum(scores[key][0] == 1 for key in chosen)
        total = len(positive) + len(chosen)
        decisions.append({'threshold': t, 'positive_ids': chosen, 'tp': tp, 'fp': len(chosen) - tp,
                          'fn': len(positive) - tp, 'f1': 2 * tp / total if total else None})
    return {'positive_scores': positive, 'negative_scores': negative, 'decisions': decisions,
            'auc': credit / (2 * pairs) if pairs else None}


def oracle(spec):
    """Finite two-dimensional math/reference cases; no eval or submitted-code execution."""
    kind = spec.get('kind')
    if kind in WEEK4_ORACLES:
        return classification_reference(spec)
    if kind == 'axis_mean':
        matrix, axis = spec['input'], spec['axis']
        if type(axis) is not int or axis not in (0, 1) or not matrix or not matrix[0] or any(len(row) != len(matrix[0]) for row in matrix):
            raise ValueError('axis_mean requires rectangular nonempty 2D data and axis 0/1')
        vectors = list(zip(*matrix)) if axis == 0 else matrix
        return [sum(vector) / len(vector) for vector in vectors]
    if kind == 'binary_score_trace':
        return binary_score_trace(spec['rows'], spec['thresholds'])
    if kind == 'binary_metrics':
        counts = [spec[key] for key in ('tp', 'fp', 'fn', 'tn')]
        if any(type(x) is not int or x < 0 for x in counts):
            raise ValueError('Binary counts must be nonnegative integers')
        tp, fp, fn, tn = counts
        zero = spec.get('zero_division')
        def ratio(numerator, denominator):
            if denominator:
                return numerator / denominator
            if zero in (0, 1) and type(zero) is int:
                return zero
            raise ValueError('Undefined ratio requires explicit zero_division 0 or 1; otherwise abstain')
        return {'accuracy': ratio(tp + tn, sum(counts)), 'precision': ratio(tp, tp + fp),
                'recall': ratio(tp, tp + fn), 'f1': ratio(2 * tp, 2 * tp + fp + fn)}
    if kind == 'weighted_sum':
        weights, values = spec['weights'], spec['values']
        if not weights or len(weights) != len(values) or any(x < 0 for x in weights) or not math.isclose(sum(weights), 1):
            raise ValueError('Weights must be nonnegative, aligned and sum to one')
        return sum(w * v for w, v in zip(weights, values))
    if kind == 'split_fit':
        train, validation, test = (set(spec[key]) for key in ('train', 'validation', 'test'))
        fit = set(spec['fit_ids'])
        result = {'disjoint': not (train & validation or train & test or validation & test),
                  'fit_train_only': fit <= train, 'test_used_for_selection': bool(spec['test_used_for_selection'])}
        if 'required_fit_ids' in spec:
            required = spec['required_fit_ids']
            cohorts = [spec[k] for k in ('train', 'validation', 'test', 'fit_ids', 'required_fit_ids')]
            if (not required or not all(isinstance(group, list) for group in cohorts)
                    or any(type(k) not in (str, int) or (isinstance(k, str) and not k.strip())
                           for group in cohorts for k in group)
                    or type(spec['test_used_for_selection']) is not bool
                    or any(len(set(group)) != len(group) for group in cohorts[:3])
                    or len(set(required)) != len(required) or not set(required) <= train):
                raise ValueError('Expected distinct required training IDs for this stage or fold')
            result['fit_matches_required'] = fit == set(required) and len(fit) == len(spec['fit_ids'])
        return result
    raise ValueError('Unsupported reference check: ' + ascii(kind))


def _same(actual, expected):
    if type(actual) is bool or type(expected) is bool:
        return type(actual) is type(expected) and actual == expected
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(_same(a, e) for a, e in zip(actual, expected))
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(_same(actual[k], expected[k]) for k in actual)
    return actual == expected


def qualification(record, root):
    """Inspect one reusable evaluator/domain record independently of lesson readiness."""
    for key in ('domain', 'reviewer', 'author'):
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError('Qualification needs ' + key)
    controls = record.get('controls')
    if not isinstance(controls, list) or any(not isinstance(c, dict) for c in controls):
        raise ValueError('Qualification needs a control array')
    ids = [c.get('case_id') for c in controls]
    if any(not isinstance(k, str) or not k for k in ids) or len(ids) != len(set(ids)):
        raise ValueError('Control IDs must be distinct and nonempty')
    for c in controls:
        if c.get('expected') not in ('passed', 'failed') or c.get('observed') not in STATES:
            raise ValueError('Invalid control outcome')
    good = [c for c in controls if c['expected'] == 'passed']
    faults = [c for c in controls if c['expected'] == 'failed']
    counts = {'false_rejects': sum(c['observed'] != 'passed' for c in good),
              'missed_faults': sum(c['observed'] != 'failed' for c in faults)}
    tolerance = record.get('tolerance')
    version = file_digest(Path(__file__))
    if record.get('evaluator_sha256') != version:
        status = 'stale'
    elif not good or not faults:
        status = 'not_run'
    elif (record['reviewer'].strip().casefold() == record['author'].strip().casefold()
          or any(not _evidence(c.get('evidence'), root) or
                 not all(e.get('path') for e in c['evidence']) for c in controls)
          or not isinstance(tolerance, dict)
          or any(type(tolerance.get(k)) is not int or tolerance[k] < 0 for k in counts)):
        status = 'uncertain'
    else:
        status = 'failed' if any(v > tolerance[k] for k, v in counts.items()) else 'passed'
    return {'status': status, 'domain': record['domain'], 'evaluator_sha256': version,
            'known_good': len(good), 'known_fault': len(faults), **counts}


def evaluate(bundle, root=ROOT):
    validate(bundle)
    files = _EvaluationFiles(root)
    freshness_by_id = {}

    def current(review):
        # Review IDs are unique within this validated bundle. K12 must report
        # the same evidence used by the individual criterion, including failures.
        if review['id'] not in freshness_by_id:
            freshness_by_id[review['id']] = review_freshness(bundle, review, root, _files=files)
        return freshness_by_id[review['id']]

    def reviewed(criterion, object_id):
        return _review(bundle, criterion, object_id, root, current=current)

    catalog = files.read(CATALOG, load)
    contract = files.read(CONTRACT, load)
    criteria = {x['id']: x for x in catalog['criteria']}
    findings, checks = [], []
    def result(cid, status, measurement, objects=None):
        checks.append({'id': cid, 'status': status, 'measurement': measurement})
        if status != 'passed':
            findings.append({'criterion_id': cid, 'status': status, 'severity': criteria[cid]['severity'],
                             'objects': sorted(objects or []), 'measurement': measurement})
    def aggregate(values):
        return 'failed' if 'failed' in values else 'uncertain' if 'uncertain' in values else 'not_run' if not values or 'not_run' in values else 'passed'
    plan, _, _ = read_plan(root, _files=files)
    artifact_path = safe_file(root, bundle['artifact']['path'])
    actual_sha = files.read(bundle['artifact']['path'])
    artifact_ok = actual_sha == bundle['artifact']['sha256']
    target_ok = all(bundle['target'].get(key) == contract[key] for key in ('competition_year', 'division'))
    result('K01', 'passed' if plan['status'] == 'passed' and artifact_ok and target_ok else 'failed',
           {'baseline': plan['status'], 'artifact_digest_matches': artifact_ok, 'target_matches': target_ok})
    units = {x['id']: x for x in bundle['units']}
    claims = {x['id']: x for x in bundle['claims']}
    expected = set(bundle['target']['objective_ids'])
    missing = expected - units.keys()
    selected = [units[k] for k in sorted(expected & units.keys())]
    blueprints = {x['id']: x for x in files.read(UNIT_SPECIFICATIONS, load)['units']}
    topics = {t['id']: t for t in contract['topics']}
    coverage, staged = [], []
    plan_regions = files.read(contract['baseline']['path'], regions)
    for unit in selected:
        ids = unit['syllabus_ids']
        if not ids or any(key not in topics for key in ids):
            coverage.append('failed')
        else:
            mode = unit.get('mode_evidence', {})
            expected_theory = any(topics[key]['theory'] for key in ids)
            expected_practical = any(topics[key]['practical'] for key in ids)
            if (expected_practical and unit.get('stage') == 'foundation' and
                    unit.get('claimed_depth') == 'concept' and bundle['target']['coverage_claim'] == 'selected_scope'):
                handoff = unit.get('continuation') or {}
                week = handoff.get('week')
                topic_ids = sorted(key for key in ids if topics[key]['practical'])
                if (type(week) is int and type(unit.get('week')) is int and unit['week'] < week <= 10
                        and handoff.get('plan_locator') == '#week-' + str(week)
                        and handoff['plan_locator'] in plan_regions and handoff.get('topic_ids') == topic_ids
                        and all(isinstance(handoff.get(k), str) and handoff[k].strip()
                                for k in ('owner_unit', 'practical_task'))):
                    staged.append({'from_unit': unit['id'], **handoff})
                    expected_practical = False
            contradictory = (expected_practical and unit.get('claimed_depth') not in ('guided', 'independent'))
            missing_modes = ((expected_theory and mode.get('theory') != 'passed') or
                             (expected_practical and mode.get('practical') != 'passed'))
            coverage.append('failed' if contradictory else 'not_run' if missing_modes else reviewed('K02', unit['id']))
    covered = {key for unit in selected for key in unit['syllabus_ids']}
    full_missing = set(topics) - covered if bundle['target']['coverage_claim'] == 'full_syllabus' else set()
    result('K02', aggregate(coverage + (['not_run'] if missing or full_missing else [])),
           {'requested_objectives': len(expected), 'present': len(selected), 'missing': sorted(missing),
            'deferred_practical': staged, 'planned_topics': sorted(covered), 'full_claim_missing_topics': sorted(full_missing),
            'scheduled_topics_in_plan': 60, 'scheduled_is_not_achieved': True}, missing | full_missing)
    # A staged concept notebook with no executable cells and no promised coding
    # activity can be reviewed as a reading. Any supplied code stays in scope.
    reading_units = set()
    if staged and artifact_path.suffix == '.ipynb':
        notebook = load(artifact_path)
        if notebook.get('nbformat') == 4 and notebook.get('cells') and all(
                c.get('cell_type') in ('markdown', 'raw') for c in notebook['cells']):
            reading_units = {h['from_unit'] for h in staged if 'coding' not in units[h['from_unit']]['chain']}
    def roles_for(unit):
        if unit['id'] in reading_units:
            return ('theory', 'noncoding', 'assessment')
        return ('theory', 'noncoding', 'coding', 'assessment')
    allocation_states, allocation_details = [], []
    by_week = {}
    for allocation in bundle['lesson_allocations']:
        week = allocation.get('week')
        if type(week) is not int or week in by_week or not 1 <= week <= 10:
            raise ValueError('Lesson allocation weeks must be unique integers 1–10')
        blocks = allocation.get('blocks')
        if not isinstance(blocks, list) or not blocks:
            raise ValueError('Lesson allocations need nonempty block arrays')
        ids = [b.get('id') for b in blocks]
        if any(not isinstance(x, str) or not x for x in ids) or len(set(ids)) != len(ids):
            raise ValueError('Class block IDs must be unique')
        if any(type(b.get('minutes')) is not int or b['minutes'] < 0 or b.get('kind') not in ('theory', 'noncoding', 'coding') for b in blocks):
            raise ValueError('Class blocks need defined kinds and nonnegative integer minutes')
        expected_week = next(x for x in contract['weeks'] if x['week'] == week)
        totals = {kind: sum(b['minutes'] for b in blocks if b['kind'] == kind) for kind in ('theory', 'noncoding', 'coding')}
        written = sum(b.get('written_minutes', 0) for b in blocks)
        valid = (sum(totals.values()) == 120 and written == 10 and
                 all(totals[k] == expected_week[k + '_minutes'] for k in totals) and
                 all(type(b.get('written_minutes', 0)) is int and 0 <= b.get('written_minutes', 0) <= b['minutes'] and
                     (b.get('written_minutes', 0) == 0 or b['kind'] == 'noncoding') for b in blocks))
        by_week[week] = {b['id'] for b in blocks}
        allocation_states.append('passed' if valid else 'failed')
        allocation_details.append({'week': week, 'totals': totals, 'written_minutes_inside_blocks': written})
    for unit in selected:
        # A required outside task must cite its own ledger entry and exact cell.
        # Never charge its minutes to the classroom block or accept optional work.
        week_number = unit.get('week')
        ledger = next((x for x in bundle['lesson_allocations'] if x['week'] == week_number), {})
        for role in roles_for(unit):
            link = unit['chain'].get(role, {})
            activity = link.get('activity_id')
            if link.get('phase') == 'required_outside':
                outside = ledger.get('outside_work')
                assignments = [a for a in outside if isinstance(a, dict) and
                               a.get('id') == activity] if isinstance(outside, list) else []
                referenced = assignments[0] if len(assignments) == 1 else {}
                if (activity in by_week.get(week_number, set()) or referenced.get('required') is not True or
                        type(referenced.get('minutes')) is not int or referenced['minutes'] <= 0 or
                        not isinstance(referenced.get('locators'), list) or
                        not link.get('locator') or link['locator'] not in referenced['locators']):
                    allocation_states.append('not_run')
            elif link.get('phase', 'class') != 'class' or activity not in by_week.get(week_number, set()):
                allocation_states.append('not_run')
    homework_details = []
    cap = bundle['policy'].get('maximum_required_homework_minutes')
    allocations = {x['week']: x for x in bundle['lesson_allocations']}
    selected_weeks = {u.get('week') for u in selected if type(u.get('week')) is int and 1 <= u['week'] <= 10}
    for week in sorted(selected_weeks):
        governed = next(x for x in contract['weeks'] if x['week'] == week)
        lower, upper = [hours * 60 for hours in governed['required_self_study_hours']]
        outside = allocations.get(week, {}).get('outside_work')
        detail = {'week': week, 'baseline_required_minutes': [lower, upper],
                  'weekly_cap_minutes': cap, 'required_minutes': None, 'optional_minutes': None}
        if outside is not None:
            if not isinstance(outside, list) or any(not isinstance(x, dict) for x in outside):
                raise ValueError('outside_work must be an object array')
            ids = [x.get('id') for x in outside]
            if any(not isinstance(x, str) or not x for x in ids) or len(ids) != len(set(ids)):
                raise ValueError('Outside-work IDs must be unique nonempty strings per week')
            if any(type(x.get('required')) is not bool or type(x.get('minutes')) is not int or x['minutes'] < 0 for x in outside):
                raise ValueError('Outside work needs boolean required and nonnegative integer minutes')
            detail['required_minutes'] = sum(x['minutes'] for x in outside if x['required'])
            detail['optional_minutes'] = sum(x['minutes'] for x in outside if not x['required'])
            if detail['required_minutes'] < lower:
                allocation_states.append('failed')
                detail['ledger_status'] = 'required_plan_work_not_accounted'
            else:
                detail['ledger_status'] = 'recorded_estimate_not_observed_time'
        else:
            detail['ledger_status'] = 'not_recorded'
        if cap is None:
            detail['cap_status'] = 'not_agreed_not_assessed'
        elif upper > cap or (outside is not None and detail['required_minutes'] > cap):
            allocation_states.append('failed')
            detail['cap_status'] = 'exceeded'
        elif outside is None:
            allocation_states.append('not_run')
            detail['cap_status'] = 'current_required_work_ledger_missing'
        else:
            detail['cap_status'] = 'within_declared_cap'
        homework_details.append(detail)
    result('K03', 'failed' if plan['status'] == 'failed' else aggregate(allocation_states + (['not_run'] if missing else [])),
           {'baseline_weeks': plan['weeks'], 'material_allocations': allocation_details, 'errors': plan['errors'],
            'actual_completion_time': 'unobserved', 'outside_work_is_separate': True,
            'homework_cap_period': 'each_selected_week', 'outside_work': homework_details})
    actual_regions = files.read(bundle['artifact']['path'], regions)
    position = {locator: n for n, locator in enumerate(actual_regions)}
    prerequisite_states, chain_states, execution_states, assessment_states = [], [], [], []
    for unit in selected:
        prerequisites = unit['prerequisites']
        states = []
        blueprint = blueprints.get(unit['id'])
        expected_prerequisites = set(blueprint['prerequisite_ids']) if blueprint else None
        if not bundle['synthetic'] and (expected_prerequisites is None or not expected_prerequisites <= {x.get('id') for x in prerequisites}):
            states.append('failed')
        for req in prerequisites:
            route = req.get('support_before_use')
            if not all(isinstance(req.get(k), str) and req[k].strip() for k in ('id', 'task', 'expected')) or not route:
                states.append('not_run')
                continue
            support, use = route.get('locator'), route.get('first_use')
            if not support or not use:
                states.append('not_run')
            elif (route.get('before_unit') != unit['id'] or support not in position or use not in position
                  or position[support] > position[use]):
                states.append('failed')
            else:
                states.append('passed')
        if (prerequisites and all(status == 'passed' for status in states)) or expected_prerequisites == set():
            states.append(reviewed('K04', unit['id']))
        prerequisite_states.append(aggregate(states))
        roles = unit['chain']
        concepts = set(unit['concept_ids'])
        valid_roles = all(isinstance(roles.get(role), dict) and roles[role].get('locator') and
                          roles[role].get('expected_behavior') and roles[role].get('locator') in actual_regions and set(roles[role].get('concept_ids', [])) == concepts
                          for role in roles_for(unit))
        chain_states.append(reviewed('K05', unit['id']) if valid_roles and concepts else 'failed')
        assess = roles.get('assessment', {})
        independent = unit.get('claimed_depth') == 'independent'
        if independent and assess.get('help') != 'none':
            assessment_states.append('failed')
        elif independent and not assess.get('new_input'):
            assessment_states.append('failed')
        else:
            assessment_states.append(reviewed('K09', unit['id']))
        execution = unit['execution']
        if unit['id'] in reading_units and not execution:
            execution_states.append('passed')
        elif execution.get('status') != 'passed':
            execution_states.append(execution.get('status') if execution.get('status') in STATES else 'not_run')
        elif (execution.get('artifact_sha256') != actual_sha or (type(execution.get('exit_code')) is not int or execution['exit_code'] != 0) or
              not all(execution.get(key) for key in ('command', 'environment')) or
              execution.get('clean_run') is not True or execution.get('new_input') is not True or
              not execution.get('assertions') or any(x.get('status') != 'passed' for x in execution['assertions']) or
              not _evidence(execution.get('evidence', []), root, _files=files) or
              not any('path' in x for x in execution.get('evidence', []))):
            execution_states.append('failed')
        else:
            execution_states.append('passed')
    extra = ['not_run'] if missing else []
    result('K04', aggregate(prerequisite_states + extra), {'material_units': len(selected), 'learner_observation': 'outside_scope', 'missing_units': sorted(missing)}, [u['id'] for u, status in zip(selected, prerequisite_states) if status != 'passed'])
    result('K05', aggregate(chain_states + extra), {'linked_units': len(selected), 'semantic_review_required': True}, [u['id'] for u, status in zip(selected, chain_states) if status != 'passed'])
    referenced_claims = {key for unit in selected for key in unit['claim_ids']}
    theory_states = [reviewed('K06', key) for key in sorted(referenced_claims)]
    if any(not unit['claim_ids'] for unit in selected):
        theory_states.append('not_run')
    result('K06', aggregate(theory_states + extra), {'claims': sorted(referenced_claims), 'reviewed_records_only': True}, [key for key, status in zip(sorted(referenced_claims), theory_states) if status != 'passed'])
    numerical = []
    numerical_details = []
    for cid in sorted(referenced_claims):
        claim = claims[cid]
        if 'oracle' not in claim:
            continue
        try:
            actual = oracle(claim['oracle'])
            status = 'passed' if _same(actual, claim['oracle'].get('expected')) else 'failed'
            if claim['oracle']['kind'] == 'split_fit' and (
                    not actual['disjoint'] or not actual['fit_train_only'] or actual['test_used_for_selection']
                    or not actual.get('fit_matches_required', True)):
                status = 'failed'
            numerical_details.append({'claim_id': cid, 'status': status, 'actual': actual})
        except (ValueError, KeyError, TypeError, ZeroDivisionError, OverflowError) as exc:
            status = 'uncertain'
            numerical_details.append({'claim_id': cid, 'status': status, 'reason': str(exc)})
        numerical.append(status)
    unit_oracles, oracle_gaps = [], []
    for unit in selected:
        blueprint = blueprints.get(unit['id'])
        # Real unit requirements come from the versioned specification. Synthetic
        # custom units must declare an explicit contract, including an empty list.
        required = blueprint['oracle_kinds'] if blueprint else unit.get('oracle_kinds') if bundle['synthetic'] else None
        present = {claims[cid].get('oracle', {}).get('kind') for cid in unit['claim_ids'] if 'oracle' in claims[cid]}
        missing_kinds = sorted(set(required) - present) if required is not None else []
        status = 'uncertain' if required is None else 'not_run' if missing_kinds else 'passed'
        numerical.append(status)
        if status != 'passed':
            oracle_gaps.append(unit['id'])
        unit_oracles.append({'unit_id': unit['id'], 'required_kinds': required,
                             'present_kinds': sorted(present), 'missing_kinds': missing_kinds,
                             'status': status, 'basis': 'versioned_unit_specification' if blueprint else 'synthetic_declaration' if bundle['synthetic'] else 'missing_unit_specification'})
    result('K07', aggregate(numerical + extra), {'reference_checks': numerical_details, 'unit_requirements': unit_oracles,
           'empty_requirement': 'No numerical oracle is required; semantic and execution checks still apply.'},
           [x['claim_id'] for x in numerical_details if x['status'] != 'passed'] + oracle_gaps)
    result('K08', aggregate(execution_states + extra), {'execution_units': [u['id'] for u in selected if u['id'] not in reading_units or u['execution']], 'non_executable_foundations': sorted(reading_units), 'does_not_authenticate_execution': True}, [u['id'] for u, status in zip(selected, execution_states) if status != 'passed'])
    result('K09', aggregate(assessment_states + extra), {'assessments_checked': len(selected), 'learning_outcomes': bundle['target'].get('learning_outcomes', 'untested')}, [u['id'] for u, status in zip(selected, assessment_states) if status != 'passed'])
    reads = {x['id']: x for x in bundle['source_reads']}
    source_states = []
    for cid in sorted(referenced_claims):
        claim = claims[cid]
        if not claim['source_ids']:
            source_states.append('not_run')
        for sid in claim['source_ids']:
            read = reads.get(sid)
            if not read:
                source_states.append('not_run')
                continue
            empirical = claim.get('claim_type') == 'empirical_effect'
            required = ('method', 'result', 'limitation') if empirical else ('finding', 'limitation')
            adequate = (read.get('kind') in ('official', 'academic_primary', 'documentation') and
                        read.get('extent') in ('relevant_sections', 'full_text') and
                        all(read.get(key) for key in ('url', 'version', 'accessed_at', 'locator', *required)))
            source_states.append('passed' if adequate else 'uncertain')
    result('K10', aggregate(source_states + extra), {'claim_count': len(referenced_claims), 'read_receipts': len(reads), 'reading_authenticity': 'not_authenticated'}, sorted(referenced_claims))
    cycles = bundle['research_cycles']
    cycle_states, active_cycles = [], []
    for oid in sorted(referenced_claims):
        matches = [c for c in cycles if isinstance(c.get('object_ids'), list) and oid in c['object_ids']]
        if not matches:
            cycle_states.append('not_run')
            active_cycles.append({'object_id': oid, 'cycle_id': None, 'status': 'not_run'})
            continue
        cycle = matches[-1]
        valid = all(cycle.get(key) for key in ('trigger', 'queries', 'source_ids', 'disposition', 'reason'))
        valid &= isinstance(cycle.get('queries'), list) and all(isinstance(q, str) and bool(q.strip()) for q in cycle.get('queries', []))
        contexts = cycle.get('object_contexts', {})
        context_error = None
        try:
            current_context = object_fingerprint(bundle, 'K10', oid, root, _files=files)
        except (OSError, ValueError, UnicodeError) as exc:
            current_context, context_error = None, str(exc)
        valid &= current_context is not None and isinstance(contexts, dict) and contexts.get(oid) == current_context
        source_ids = cycle.get('source_ids', [])
        valid &= isinstance(source_ids, list) and all(sid in reads for sid in source_ids)
        valid &= set(claims[oid]['source_ids']) <= set(source_ids)
        status = 'passed' if valid and cycle.get('disposition') in ('updated', 'unchanged') else 'uncertain'
        cycle_states.append(status)
        active_cycles.append({'object_id': oid, 'cycle_id': cycle['id'], 'status': status,
                              'context_error': context_error})
    result('K11', aggregate(cycle_states + extra), {'cycles': len(cycles), 'active_by_object': active_cycles,
           'selection': 'last_appended_cycle_per_current_claim', 'automatic_search': False},
           [x['object_id'] for x in active_cycles if x['status'] != 'passed'])
    current_objects = {u['id'] for u in selected} | referenced_claims
    latest = {}
    for review in bundle['reviews']:
        if review.get('object_id') in current_objects and review.get('criterion_id') in REVIEW_CRITERIA:
            latest[(review['criterion_id'], review['object_id'])] = review
    freshness = [current(review) for review in latest.values()]
    stale = [item['review_id'] for item in freshness if item['status'] == 'review_required']
    binding_tasks = [item for item in freshness if item['binding_status'] != 'bound']
    active_review_ids = {r['id'] for r in latest.values()}
    historical = [r['id'] for r in bundle['reviews'] if r['id'] not in active_review_ids]
    result('K12', 'uncertain' if stale or binding_tasks else 'passed', {'stale_review_ids': stale,
           'binding_tasks': binding_tasks, 'review_freshness': freshness,
           'fingerprint_mismatch_review_ids': [item['review_id'] for item in freshness if item['context_changed']],
           'active_review_ids': sorted(active_review_ids), 'historical_review_ids': historical,
           'selection': 'last_appended_review_per_criterion_and_current_object',
           'dependency_nodes': len(bundle['dependencies']),
           'limit': 'Source and region hashes detect changes, not meaning or learner outcomes. Missing bindings do not establish a content defect.'},
           [item['object_id'] for item in freshness if item['status'] != 'current'])
    keys, unavailable_candidates = [], []
    for item in bundle['candidates']:
        try:
            keys.append(candidate_key(bundle, item, root))
        except (OSError, ValueError, UnicodeError) as exc:
            unavailable_candidates.append(candidate_context_error(bundle, item, root, exc))
    repeats = sorted({key for key in keys if keys.count(key) > 1})
    result('K13', 'uncertain' if unavailable_candidates else 'passed',
           {'exact_duplicate_proposals': len(repeats), 'action': 'suppress_duplicates',
            'semantic_merge': False, 'unavailable_contexts': unavailable_candidates},
           [item['object_id'] for item in unavailable_candidates])
    agreed = (bundle['policy']['agreed'] and bool(bundle['policy'].get('decision_ref')) and
              bundle['policy'].get('agreement_fingerprint') == agreement_fingerprint(bundle, root))
    result('K14', 'passed' if agreed else 'uncertain', {'priority_policy': 'agreed_record' if agreed else 'proposal',
           'checkpoint_due': bundle['checkpoint']['minutes_since'] >= 30, 'thresholds_not_invented': True,
           'agreement_fingerprint': agreement_fingerprint(bundle, root)})
    learning_claim = bundle['target'].get('learning_outcomes', 'untested')
    claim_status = 'passed' if learning_claim in ('untested', 'outside_scope') else 'failed'
    result('K15', aggregate([claim_status] + extra),
           {'learning_outcomes': learning_claim, 'learner_observation': 'outside_scope',
            'evaluator_qualification': 'separate_version_and_domain_record',
            'action': 'correct_outcome_claim' if claim_status == 'failed' else None},
           sorted(expected) if claim_status == 'failed' else [])
    explanation_states, explanation_details = [], []
    theory_rubric = files.read(THEORY_SPECIFICATION, load)
    theory_ids = {x['id'] for x in theory_rubric['checks']}
    actual_regions = files.read(bundle['artifact']['path'], regions)
    for unit in selected:
        blueprint = blueprints.get(unit['id'])
        required = blueprint['explanation_checks'] if blueprint else unit.get('explanation_checks') if bundle['synthetic'] else None
        registered = unit.get('explanation_regions', {})
        if required is None:
            explanation_states.append('uncertain')
            explanation_details.append({'unit_id': unit['id'], 'status': 'uncertain', 'reason': 'missing_unit_explanation_contract'})
            continue
        expected_checks = set(required) | set(registered) | {'T05'}
        matches = [r for r in bundle['reviews'] if r.get('criterion_id') == 'K16' and r.get('object_id') == unit['id']]
        review = matches[-1] if matches else None
        subchecks = review.get('subchecks', {}) if review else {}
        if not isinstance(subchecks, dict):
            subchecks = {}
        states, details = [], []
        for identifier in sorted(expected_checks):
            locations = registered.get(identifier)
            subcheck = subchecks.get(identifier)
            if identifier not in theory_ids:
                status, reason = 'failed', 'unknown_theory_check'
            elif not isinstance(locations, list) or not locations:
                status, reason = 'not_run', 'explanation_regions_missing'
            elif any(not isinstance(loc, str) or loc not in actual_regions for loc in locations):
                status, reason = 'failed', 'explanation_region_not_found'
            elif not isinstance(subcheck, dict):
                status, reason = 'not_run', 'independent_subcheck_missing'
            else:
                status = subcheck.get('status', 'not_run')
                reason = 'recorded_review_outcome'
                if status not in STATES:
                    status, reason = 'uncertain', 'unknown_subcheck_outcome'
                if status == 'passed':
                    covered = subcheck.get('artifact_locators')
                    complete = (isinstance(covered, list) and all(isinstance(loc, str) for loc in covered)
                                and set(covered) == set(locations))
                    if not complete or not _evidence(subcheck.get('evidence', []), root, _files=files):
                        status, reason = 'uncertain', 'subcheck_support_or_region_coverage_missing'
            states.append(status)
            details.append({'id': identifier, 'status': status, 'reason': reason, 'artifact_locators': locations})
        states.append(reviewed('K16', unit['id']))
        status = aggregate(states)
        explanation_states.append(status)
        explanation_details.append({'unit_id': unit['id'], 'status': status, 'checks': details,
                                    'review_id': review['id'] if review else None})
    result('K16', aggregate(explanation_states + extra), {'units': explanation_details,
           'rubric_revision': theory_rubric['revision'], 'semantic_understanding': 'not_automated',
           'learner_understanding': 'outside_material_review'},
           [u['id'] for u, status in zip(selected, explanation_states) if status != 'passed'])
    discovery_report = None
    discovery_ready = bundle['synthetic']
    if bundle.get('discovery') is not None:
        import discovery_loop
        discovery_report = discovery_loop.inspect(files.read(bundle['discovery']['path'], discovery_loop.load), root)
        scope = discovery_report['scope']
        discovery_path = scope.get('artifact_path', scope['lesson_path'])
        discovery_ready = (discovery_report['ready_for_review'] and discovery_report['synthetic'] == bundle['synthetic']
                           and discovery_path == bundle['artifact']['path']
                           and scope.get('artifact_sha256', actual_sha) == actual_sha)
    ready = all(check['status'] == 'passed' for check in checks) and discovery_ready
    files.verify()
    return {'schema_version': 1, 'authority': 'advisory_only', 'synthetic': bundle['synthetic'],
            'revision': bundle['revision'], 'bundle_sha256': digest(bundle), 'artifact_sha256': actual_sha,
            'specification_sha256': files.read(CATALOG), 'specification_revision': catalog['revision'],
            'evaluator_sha256': file_digest(Path(__file__)),
            'ready_for_review': ready, 'status': 'passed' if ready else 'failed' if any(c['status'] == 'failed' for c in checks) else 'uncertain',
            'checks': checks, 'findings': findings, 'discovery': discovery_report,
            'selective_review': next(check['measurement'] for check in checks if check['id'] == 'K12'),
            'discovery_gate': 'recorded_ready' if discovery_ready else 'discovery_unresolved' if discovery_report else 'discovery_missing',
            'limits': ['Semantic judgments and source reading are recorded claims, not authenticated facts.',
                       'Synthetic success is not real material readiness.', 'No worker, scheduler, writer or publisher is executed.']}


def agreement_fingerprint(bundle, root=ROOT):
    contract = load(safe_file(root, CONTRACT))
    return digest({'criteria': load(safe_file(root, CATALOG)),
                   'unit_specifications': load(safe_file(root, UNIT_SPECIFICATIONS)),
                   'theory_specification': load(safe_file(root, THEORY_SPECIFICATION)),
                   'governing_scope': {key: contract[key] for key in ('competition_year', 'division', 'syllabus_label', 'class_minutes')},
                   'official_modes': [{k: t[k] for k in ('id', 'theory', 'practical')} for t in contract['topics']],
                   'target': bundle['target'], 'budget': bundle['budget'],
                   'review_profile': 'lesson-material-v2',
                   'maximum_required_homework_minutes': bundle['policy'].get('maximum_required_homework_minutes'),
                   'checkpoint_minutes': 30})


def candidate_key(bundle, candidate, root=ROOT):
    return digest({'criterion': candidate['criterion_id'], 'object': candidate['object_id'],
                   'hypothesis': candidate['hypothesis'].strip(), 'action': candidate['action'].strip(),
                   'new_evidence_basis': candidate.get('evidence_basis', []),
                   'context': object_fingerprint(bundle, candidate['criterion_id'], candidate['object_id'], root)})


def candidate_context_error(bundle, candidate, root, error):
    """Only a located unavailable binding permits partial proposal diagnostics."""
    if candidate['criterion_id'] not in {item['id'] for item in load(safe_file(root, CATALOG))['criteria']} or candidate['object_id'] not in {item['id'] for item in bundle['units'] + bundle['claims']}:
        raise error
    unavailable = [item for item in context_bindings(bundle, candidate['object_id'], root) if item.get('error')]
    if not unavailable:
        raise error
    return {'candidate_id': candidate['id'], 'object_id': candidate['object_id'],
            'criterion_id': candidate['criterion_id'], 'error': str(error), 'bindings': unavailable}


def plan_work(bundle, root=ROOT, *, report=None):
    if report is None:
        report = evaluate(bundle, root)
    previous = {x['key']: x for x in bundle['attempts'] if x.get('outcome') in ('accepted', 'rejected', 'no_change')}
    ranked, skipped, seen = [], [], set()
    candidates = copy.deepcopy(bundle['candidates'])
    existing_targets = {(x['criterion_id'], x['object_id']) for x in candidates}
    binding_objects = {item['object_id'] for item in report['selective_review']['binding_tasks']}
    binding_only_reviews = {(item['criterion_id'], item['object_id'])
                            for item in report['selective_review']['binding_tasks']
                            if item['status'] != 'review_required'}
    object_ids = {x['id'] for x in bundle['units'] + bundle['claims']}
    for finding in report['findings']:
        for oid in finding['objects']:
            if (finding['criterion_id'], oid) in binding_only_reviews and finding['status'] == 'uncertain':
                # One explicit binding/impact task comes before classifying the
                # content effect; do not manufacture a full review campaign.
                continue
            if oid in object_ids and (finding['criterion_id'], oid) not in existing_targets:
                candidates.append({'id': 'finding:' + finding['criterion_id'] + ':' + oid,
                                   'criterion_id': finding['criterion_id'], 'object_id': oid,
                                   'severity': finding['severity'], 'confidence': 'confirmed' if finding['status'] == 'failed' else 'unresolved',
                                   'hypothesis': 'Resolve ' + finding['status'] + ' ' + finding['criterion_id'] + ' evidence for ' + oid,
                                   'action': ('Declare missing plan bindings and append an independent impact confirmation; preserve existing reviews.'
                                              if finding['criterion_id'] == 'K12' and oid in binding_objects else
                                              'Inspect the criterion measurement and original evidence; make one scoped correction or record abstention.'),
                                   'work_kind': 'binding_or_impact_confirmation' if finding['criterion_id'] == 'K12' and oid in binding_objects else 'scoped_review_or_correction'})
    for item in candidates:
        matching = [f for f in report['findings'] if f['criterion_id'] == item['criterion_id'] and item['object_id'] in f['objects'] and f['status'] == 'failed']
        if matching:
            computed_severity = min((f['severity'] for f in matching), key=lambda x: TIERS[x])
            if TIERS[computed_severity] < TIERS[item['severity']]:
                item['severity'] = computed_severity
            item['confidence'] = 'confirmed'
            item['priority_basis'] = 'computed_failed_criterion'
        try:
            key = candidate_key(bundle, item, root)
        except (OSError, ValueError, UnicodeError) as exc:
            diagnostic = candidate_context_error(bundle, item, root, exc)
            item['context_status'] = 'unavailable'
            item['context_error'] = diagnostic
            key = digest({'criterion': item['criterion_id'], 'object': item['object_id'],
                          'hypothesis': item['hypothesis'], 'action': item['action'],
                          'unavailable_context': diagnostic})
        if key in seen or key in previous:
            skipped.append({'id': item['id'], 'key': key, 'reason': previous.get(key, {}).get('reason', 'exact_duplicate')})
            continue
        seen.add(key)
        affected = impact(bundle, [item['object_id']])['affected']
        # Unresolved possible critical defects get evidence-gathering priority P1, not a false confirmed P0 label.
        tier = max(TIERS[item['severity']], 1) if item['confidence'] == 'unresolved' else TIERS[item['severity']]
        ranked.append({**copy.deepcopy(item), 'key': key, 'priority': 'P' + str(tier),
                       'affected_ids': affected, '_rank': (tier, -len(affected), item['id'])})
    discovery = report['discovery']
    repair_ids = set()
    bound = False
    if discovery and discovery['status'] == 'needs_work' and discovery['synthetic'] == bundle['synthetic']:
        scope = discovery['scope']
        bound = (scope.get('artifact_path', scope['lesson_path']) == bundle['artifact']['path'] and
                 scope.get('artifact_sha256', report['artifact_sha256']) == report['artifact_sha256'] and
                 not any(b['code'] in ('artifact_changed', 'artifact_unreadable') for b in discovery['blockers']))
        for entry in discovery['queue'] if bound else []:
            item = entry.get('revision')
            if not item:
                continue
            key = digest({'repair': item['key'], 'artifact': report['artifact_sha256'],
                          'policy': agreement_fingerprint(bundle, root),
                          'protocol': {n: file_digest(Path(__file__).with_name(n)) for n in
                                       ('quality.py', 'workflow.py', 'discovery_loop.py', 'material_revision.py')}})
            if key in previous:
                skipped.append({'id': item['id'], 'key': key, 'reason': previous[key].get('reason', 'exact_duplicate')})
                continue
            repair_ids.add(item['id'])
            ranked.append({**item, 'key': key, 'priority': 'P1', 'affected_ids': entry['affected'],
                           '_rank': (1, -len(entry['affected']), item['id'])})
    ranked.sort(key=lambda x: x['_rank'])
    for item in ranked:
        del item['_rank']
    checkpoint_due = bundle['checkpoint']['minutes_since'] >= 30
    agreed = (bundle['policy']['agreed'] and bool(bundle['policy'].get('decision_ref')) and
              bundle['policy'].get('agreement_fingerprint') == agreement_fingerprint(bundle, root))
    trailing = 0
    for attempt in reversed(bundle['attempts']):
        if attempt.get('outcome') == 'accepted':
            break
        trailing += 1
    budget = bundle['budget']
    exhausted = ((budget.get('max_attempts') is not None and len(bundle['attempts']) >= budget['max_attempts']) or
                 (budget.get('max_elapsed_minutes') is not None and bundle['checkpoint']['elapsed_total'] >= budget['max_elapsed_minutes']) or
                 (budget.get('max_no_progress') is not None and max(trailing, bundle['checkpoint']['no_progress_count']) >= budget['max_no_progress']))
    active_tiers = [max(TIERS[f['severity']], 1) if f['status'] != 'failed' else TIERS[f['severity']] for f in report['findings']]
    best_blocker = min(active_tiers, default=4)
    selected = ranked[0] if ranked else None
    if bundle['policy']['stop_requested']:
        status, reason = 'stop', 'operator_stop'
    elif not report['checks'][0]['status'] == 'passed':
        status, reason = 'blocked', 'baseline_or_artifact_binding_failed'
    elif exhausted:
        status, reason = 'stop', 'finite_budget_exhausted'
    elif checkpoint_due:
        status, reason = 'pause', 'checkpoint_due'
    elif not agreed:
        status, reason = 'pause', 'priority_policy_requires_agreement'
    elif any(budget.get(key) is None for key in ('max_attempts', 'max_elapsed_minutes', 'max_no_progress')):
        status, reason = 'pause', 'finite_budget_requires_agreement'
    elif ranked and int(ranked[0]['priority'][1]) > best_blocker:
        status, reason = 'pause', 'blocking_finding_requires_scoped_candidate'
    elif selected and selected['id'] in repair_ids:
        status, reason = 'continue', 'source_grounded_revision'
    elif bound and selected and selected.get('priority_basis') == 'computed_failed_criterion':
        status, reason = 'continue', 'confirmed_material_defect'
    elif report['discovery_gate'] != 'recorded_ready':
        discovery_status = report['discovery']['status'] if report['discovery'] else None
        status = 'stop' if discovery_status == 'stopped' else 'pause' if discovery_status == 'paused' else 'continue'
        reason = report['discovery_gate']
    elif ranked:
        status, reason = 'continue', 'highest_priority_new_candidate'
    elif report['ready_for_review']:
        status, reason = 'stop', 'recorded_checks_ready_for_independent_final_review'
    else:
        status, reason = 'noop', 'no_new_candidate_not_complete'
    eligible = status == 'continue' and (reason in ('source_grounded_revision', 'confirmed_material_defect') or report['discovery_gate'] == 'recorded_ready')
    return {'status': status, 'reason': reason, 'authority': 'advisory_only', 'synthetic': bundle['synthetic'],
            'bundle_sha256': report['bundle_sha256'], 'artifact_sha256': report['artifact_sha256'],
            'quality_status': report['status'], 'ranked': ranked, 'skipped': skipped,
            'selective_review': report['selective_review'],
            'next_candidate': selected['id'] if selected and eligible else None,
            'discovery': report['discovery'],
            'next_discovery_action': report['discovery']['next_action'] if report['discovery'] else 'seed_external_frontier' if report['discovery_gate'] == 'discovery_missing' else None,
            'checkpoint_required_fields': ['artifact version', 'changed sources', 'checks and uncertainty',
                                           'accepted/rejected/no-change work', 'usage and remaining finite budget',
                                           'in-flight work', 'next action and unresolved decisions'],
            'limit': 'Proposal ranking does not authorize execution or establish completion.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('baseline', 'qualify', 'evaluate', 'plan', 'impact', 'review-context', 'agreement-context'))
    parser.add_argument('bundle', nargs='?', type=Path)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--changed', action='append', default=[])
    parser.add_argument('--criterion')
    parser.add_argument('--object')
    args = parser.parse_args(argv)
    try:
        if args.command == 'baseline':
            result = baseline(args.root)
        elif args.command == 'qualify':
            if args.bundle is None:
                parser.error('qualify requires an evaluator qualification record')
            result = qualification(load(args.bundle), args.root)
        else:
            if args.bundle is None:
                parser.error('This command requires a bundle')
            bundle = validate(load(args.bundle))
            if args.command == 'evaluate':
                result = evaluate(bundle, args.root)
            elif args.command == 'plan':
                result = plan_work(bundle, args.root)
            elif args.command == 'agreement-context':
                result = {'authority': 'advisory_only', 'agreement_fingerprint': agreement_fingerprint(bundle, args.root)}
            elif args.command == 'impact':
                if not args.changed:
                    parser.error('impact requires --changed')
                result = {'authority': 'advisory_only', **impact(bundle, args.changed)}
            else:
                if not args.criterion or not args.object:
                    parser.error('review-context requires --criterion and --object')
                result = {'authority': 'advisory_only', 'context_fingerprint':
                          object_fingerprint(bundle, args.criterion, args.object, args.root),
                          'plan_bindings': plan_bindings(bundle, args.object, args.root),
                          'context_bindings': context_bindings(bundle, args.object, args.root),
                          'limit': 'Context capture records no review or approval. Append an independently assessed review; hashes do not judge meaning or learner outcomes.'}
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
        return 2 if result.get('errors') else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, UnicodeError, RecursionError, OverflowError) as exc:
        print(json.dumps({'status': 'blocked', 'reason': 'invalid_quality_input',
                          'authority': 'advisory_only', 'errors': [ascii(str(exc))]}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
