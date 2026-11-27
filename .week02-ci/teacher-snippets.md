
## Executable reference solutions

### Weighting by row or by group

<!-- teacher-cell: ref-group-accuracy -->
```python
def evaluate_group_accuracy(task):
    rows = task["rows"]
    if task["unit"] == "sample":
        return sum(truth == prediction for _, truth, prediction in rows) / len(rows)
    if task["unit"] != "group":
        raise ValueError("Expected 'sample' or 'group' as the evaluation unit")

    outcomes = {}
    for group, truth, prediction in rows:
        outcomes.setdefault(group, []).append(truth == prediction)
    group_accuracies = [sum(matches) / len(matches) for matches in outcomes.values()]
    return sum(group_accuracies) / len(group_accuracies)
```

### Training eligibility and the fixed evaluation set

<!-- teacher-cell: ref-prediction-contract -->
```python
def evaluate_prediction_contract(task):
    cutoff = task["cutoff"]
    evaluation_ids = set(task["evaluation_ids"])
    training_ids = []
    evaluation_rows = []
    for row_id, group, prediction_time, label_available_time, truth, prediction in task["rows"]:
        if row_id in evaluation_ids:
            evaluation_rows.append((group, truth, prediction))
        elif prediction_time < cutoff and label_available_time <= cutoff:
            training_ids.append(row_id)

    return {
        "training_ids": sorted(training_ids),
        "score": evaluate_group_accuracy({"rows": evaluation_rows, "unit": task["unit"]}),
    }
```

### Threshold decisions and ranking quality

<!-- teacher-cell: ref-roc -->
```python
def evaluate_roc(task):
    truth = task["truth"]
    scores = task["scores"]
    predictions = [score >= task["threshold"] for score in scores]
    decisions = list(zip(truth, predictions, strict=True))
    tn = decisions.count((0, False))
    fp = decisions.count((0, True))
    fn = decisions.count((1, False))
    tp = decisions.count((1, True))

    positives = [score for label, score in zip(truth, scores, strict=True) if label == 1]
    negatives = [score for label, score in zip(truth, scores, strict=True) if label == 0]
    auc = None
    if positives and negatives:
        credit = 0.0
        for positive_score in positives:
            for negative_score in negatives:
                if positive_score > negative_score:
                    credit += 1.0
                elif positive_score == negative_score:
                    credit += 0.5
        auc = credit / (len(positives) * len(negatives))

    return {
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "tpr": tp / (tp + fn) if positives else None,
        "fpr": fp / (fp + tn) if negatives else None,
        "auc": auc,
    }
```
