"""Small executable counterchecks for published assignments, never notebook execution.

These adapters intentionally name their source cells. A changed representation
needs a fresh reading. The arithmetic is shared with the general quality gate.
"""
import ast
from fractions import Fraction
import re
from statistics import median

import quality


def _one(pattern, text):
    matches = re.findall(pattern, text)
    if len(matches) != 1:
        raise ValueError('Source anchor missing or ambiguous. Recheck the worked example.')
    return matches[0]


def _scores(text):
    return [float(Fraction(v.strip().replace('−', '-'))) for v in text.replace(' and ', ',').split(',')]


def temporal_trace(student, guide):
    """Compare the worked vector, class scores, F1 and AUC against the public row labels."""
    table = student['ae6c7104']
    rows = [line.strip('|').split('|') for line in table.splitlines() if line.startswith('|')]
    def values(name):
        matches = [[v.strip() for v in row[1:]] for row in rows if row[0].strip() == name]
        if len(matches) != 1:
            raise ValueError('Missing or duplicated row in the temporal exercise: ' + name)
        return matches[0]

    # Reconstruct the sequential request. A measurement arrives one time step
    # later. Real zero values are observations. Fit only the named training rows.
    times = [int(col.split()[-1]) for col in values('개체')[:-1]]
    train, valid = _one(r'([A-Z0-9/]+)를 훈련, ([A-Z0-9/]+)을 검증', table)
    train, valid = train.split('/'), valid.split('/')
    ids = values('대상 행')
    if len(ids) != len(set(ids)) or sorted(ids) != sorted(train + valid):
        raise ValueError('Temporal split and target rows disagree')
    truth = dict(zip(ids, map(int, values('사후 정답')), strict=True))
    latest = {}
    for key in ids:
        available = [(t, float(x)) for t, x in zip(times, values(key[0])[:-1], strict=True)
                     if x not in ('결측', '—') and t + 1 <= int(key[1:])]
        latest[key] = max(available)[1] if available else None
    fill = median(latest[k] for k in train if latest[k] is not None)
    filled = {k: fill if x is None else x for k, x in latest.items()}
    low, high = min(filled[k] for k in train), max(filled[k] for k in train)
    scores = [(filled[k] - low) / (high - low) for k in valid]
    thresholds = _scores(','.join(re.findall(r'\$([^$]+)\$', student['w02-exercise-3'])))
    data = [{'id': key, 'label': truth[key], 'score': score}
            for key, score in zip(valid, scores, strict=True)]
    trace = quality.binary_score_trace(data, thresholds)
    recent, scaled = _one(r'validation recent values \[([^]]+)\] become \[([^]]+)\]', guide)
    pos, neg = _one(r'positives score (.+?), and the negatives (.+?)\. ', guide)
    reported = {'positive_scores': sorted(_scores(pos)), 'negative_scores': sorted(_scores(neg))}
    errors = []
    if _scores(recent) != [latest[k] for k in valid] or _scores(scaled) != scores:
        errors.append('The recent values or fitted validation scores disagree with the student table')
    for key, values in reported.items():
        if values != trace[key]:
            errors.append(f'The {key} values disagree with the labels and transformed scores')
    cuts, f1 = _one(r'F1 for thresholds (.+?) is (.+?)\. ', guide)
    if _scores(cuts) != thresholds or _scores(f1) != [x['f1'] for x in trace['decisions']]:
        errors.append('The F1 trace differs from the task thresholds or score vector')
    if _scores(_one(r'AUC is [^\n]*?= ([0-9]+(?:[./][0-9]+)?)\.(?:\s|$)', guide)) != [trace['auc']]:
        errors.append('The stated AUC differs from the pairwise comparison')
    return {'anchor': 'week02_temporal_preprocessing_teacher.md exercises 2–3 / ae6c7104 / w02-exercise-3',
            'errors': errors, 'trace': trace, 'printed_groups': reported}


def gallery_trace(student, teacher):
    """Recompute the ID rule, permutation and changed-eligibility answers from public literals."""
    tree = ast.parse(student['work14'])
    def literal(name):
        values = [x.value for x in tree.body if isinstance(x, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == name for t in x.targets)]
        if len(values) != 1:
            raise ValueError('Expected one public assignment for ' + name)
        return ast.literal_eval(values[0])

    queries, gallery = literal('queries'), literal('gallery')

    table = re.findall(r'^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*(\([^)]+\))\s*\|',
                       student['q14'], re.MULTILINE)
    displayed = [[int(identifier), direction, list(ast.literal_eval(vector))]
                 for identifier, direction, vector in table]
    errors = []
    if displayed != queries + gallery:
        errors.append('The student table and starter code give different inputs or row order')

    def solve(rows):
        ids, views, vectors = map(list, zip(*rows, strict=True))
        return [quality.oracle({'kind': 'eligible_query', 'ids': ids, 'views': views,
                                'X': vectors, 'view': view, 'query': q}) for _, view, q in queries]

    corrected = [[i, 'A' if i == 8 else view, x] for i, view, x in gallery]
    normal, permuted, sensitive = solve(gallery), solve(gallery[::-1]), solve(corrected)
    answers = [ast.literal_eval(v) for v in re.findall(r'\$(\[[0-9, ]+\])\$', teacher['explain14'])]
    def first_minimum(rows):
        def distance(x, y):
            return sum((a - b) ** 2 for a, b in zip(x, y, strict=True))
        return [min((r for r in rows if r[1] != view), key=lambda r: distance(q, r[2]))[0]
                for _, view, q in queries]

    if first_minimum(gallery) == first_minimum(gallery[::-1]) == normal:
        errors.append('No input distinguishes the smaller ID from the first tied row')
    if normal != permuted or normal == sensitive:
        errors.append('Recheck whether the two controls still distinguish the intended rule')
    if answers[:2] != [normal, sensitive]:
        errors.append('Reference IDs disagree with the eligible distance rule or the direction change')
    return {'anchor': 'week04_model_selection.ipynb#work14 / week04_teacher.ipynb#explain14',
            'errors': errors, 'trace': {'original': normal, 'reversed': permuted, 'direction_changed': sensitive}}


def published_checks(root, week, books):
    folder = f'lessons/week{week:02}/'
    def sources(stem):
        return {key: ''.join(c['source']) for key, c in books[folder + stem + '.ipynb'].items()}

    if week == 2 and folder + 'week02_temporal_preprocessing.ipynb' in books:
        key = quality.safe_file(root, folder + 'week02_temporal_preprocessing_teacher.md')
        return [temporal_trace(sources('week02_temporal_preprocessing'), key.read_text(encoding='utf-8'))]
    if week == 4 and folder + 'week04_model_selection.ipynb' in books:
        return [gallery_trace(sources('week04_model_selection'), sources('week04_teacher'))]
    return []
