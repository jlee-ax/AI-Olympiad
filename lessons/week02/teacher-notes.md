# Week 2 teacher guide

## Instructional order

Students use the Week 1 notions of records, labels, means and array axes. In Week 2 they decide which data can inform learning, then compare predictions using the score specified by the task. Use the prediction and evaluation notebook for the worked split and preprocessing, the single ROC derivation, and the two independent task specifications. The temporal companion carries the same reasoning into predictions issued at different times. It contains the second independent task.

| Class block | Minutes | Work |
| --- | ---: | --- |
| Theory | 30 | Prediction-time inputs, label availability, training-only preprocessing, row and device scoring |
| Noncoding | 30 | Manually verify one fit, a confusion matrix, 0–1 loss and a change of scoring unit. Keep the existing 10-minute written component within this block. |
| Coding | 60 | Execute the worked pipelines. Start the two-specification exercise and check a temporal feature against each request time. |

For independent work, budget 360 minutes across the two notebooks. Finish the two contracts once, interpret the threshold and ROC exercise once, and complete the temporal and preprocessing exercise using the companion's independent input. Reserve time to debug and write the reasoning that led to the decisions. The minute allocations are planning figures. No timed observations of students were made.

## Worked example in the main notebook

Each row is one measurement from a device, with a later expert label. The row ID preserves order and the device ID identifies the split and scoring group. A/B train, C/D validate, and the A/B training rows with known labels are a1, a2, b1 and b2. Their nonmissing observations are 2, 4 and 6, so the training mean replacement is 4. The population standard deviation of 2, 4, 6, 4 is the square root of 2. Using the validation features in the fit would change the imputation mean to 9. The didactic control demonstrates exposure of held-out inputs. Leakage can change a score in either direction.

The fixed rule produces positive, negative, positive, positive on c1, c2, d1, d2. There is one true positive, one false negative and two false positives. Its row accuracy is 1/4, precision 1/3, recall 1/2, F1 2/5 and mean 0–1 loss 3/4. The fitted majority baseline always predicts negative in this worked tie because scikit-learn's sorted class order supplies the first tied class. On the separate unknown-label example, the known loss entries are 1, 1, 0. If a label is unknown, it cannot be scored without further determination. State the reporting convention separately whenever a metric has denominator zero.

The ROC example uses thresholds 0.5 and 0.3. The first has TPR 1/2 and FPR 1/2. The second has TPR 1 and FPR 1/2. The four positive–negative comparisons have three strict positive wins, so AUC is 3/4. A tied pair counts as half a win. Without both label classes the required comparison is undefined. The companion exercises the distinction between a fixed threshold and ranking without repeating the full derivation.

## Independent task key

**Specification A.** The eligible training IDs are a1, a2, b1 and b2. The validation order is c6, c7, d6, d7. At the fit cutoff the historical measurement a3 is already known, but its label is not; the supervised fit excludes it. The observed training mean is 2.5 and population standard deviation is the square root of 19 divided by 2. K predicts four negatives and scores 3/4, with mean 0–1 loss 1/4. R predicts four positives and scores 1/4. When the a3 label is available exactly at time 5, the stipulated inclusive arrival boundary makes it eligible. The mean then becomes (0+2+2+6+100)/5 = 22. R, refitted on this counterfactual training set, predicts negative, negative, negative, positive and scores 2/4. Retain the original selected K for the original submission exercise. Its two unlabeled predictions, in the given order w8, v8, are both negative.

**Specification B.** Train on rX, sX, tX and uX. Score rY, rY2, rY3, rY4, rY5, sY, tY and uY in that order. The train-only mean is 3 and the population standard deviation is the square root of 5. K gets five of eight rows correct and R gets four of eight. Under the specified equal-device score, K gets (1+0+0+0)/4 = 0.25 and R gets (1/5+1+1+1)/4 = 0.8. The same files select K if every row has the same weight, and select R when every device has the same weight. If U has no validation data, the four-device score cannot be computed unless the specification gives a convention. A partial score across the three represented devices must be identified as such. The original specified winner R predicts positive on rZ then negative on sZ, without refitting. The fit sees the four training rows in either scoring convention.

To check reasoning, ask each student to state the target and allowed inputs before running code. Ask them to point to the timestamp that excluded a3 and the exact denominator that selected R. If they only report the final letters K and R, inspect their training rows, per-device counts and label-free output order. Keep this key out of the classroom handouts.

## Competition sources and later lessons

Robot Chasing is an IOAI 2026 international task. Its rows are individual observations of the same six robots, with no previous observation or action provided. The public set has 600 observations per robot, so row and group accuracy agree on that balanced set. Hidden grading replaces the public observation directory with one without labels. The competition requires one action per observation in input order and averages accuracy over six robots. The unbalanced device table above is a teaching adaptation that isolates the consequence of choosing the wrong denominator. Antique illustrates that label 0 may be designated unknown by a particular problem. The domestic syllabus supports the topics; these international problems supply examples of decisions to practise. [Robot Chasing](https://raw.githubusercontent.com/IOAI-official/IOAI-2026/d14eb7f88be370ca7a4c1a2d088f4abad3c1e363/Individual-Contest/2_Robot_Chasing/statement.md) · [Antique](https://raw.githubusercontent.com/IOAI-official/IOAI-2025/main/Individual-Contest/Antique/Antique.ipynb) · [KOAI 2027 syllabus](https://kitpa.org/koai/syllabus) · [Scikit-learn leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage) · [Scikit-learn evaluation and loss](https://scikit-learn.org/stable/modules/model_evaluation.html)

In Week 3, squared and absolute loss distinguish errors of different magnitudes. Week 4 reuses the A/B/G/H candidate groups with C/D held out. Fit preprocessing separately within each fold and use the same rows for each candidate and its baseline. The A/G versus B/H hand check gives fitted means 3 and 16/3. E/F remain placeholders for a restricted final set to be constructed separately. Selection rules must be frozen before anyone involved in selection can access it. Week 5 reuses train-only fitting for learned transformations. Later image, text and audio tasks ask which original item defines a group, and which features are available at inference. The full course returns to the same choice of evaluation population. [Week 2–4 finite preparation checks](../../reviews/week02-integration-20261111/author/independent-checks.json)

## Validation

Execute the authored notebook in a fresh kernel with `teacher_validate_week02.py` and verify the two finite exercise keys with `teacher_validate_contracts.py`. The learner answer cell is a blank template. These finite controls measure the examples and the publication artifacts. The independent course assessment supplies separately generated cases.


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
