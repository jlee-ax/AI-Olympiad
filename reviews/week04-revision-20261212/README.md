# Week 4 revision and limits of the evidence

The [classroom notebook](../../lessons/week04/week04_classification.ipynb) covers questions 1–4. The [independent study notebook](../../lessons/week04/week04_model_selection.ipynb) covers 5–15. The [instructor edition](../../lessons/week04/week04_teacher.ipynb) has the prompts, worked reasoning, code, alternatives and feedback. Each HTML edition works offline with its own notebook download. Distribute only the two student editions to learners. The instructor edition is publicly accessible in the repository.

## Why these changes matter

Start from the [previous edition](https://github.com/jlee-ax/AI-Olympiad/tree/edc78f70fdd15e711b21979635cfef6d09eed576/lessons/week04). A classifier comparison should require a defensible decision. Four plausible mistakes gave exactly the same answers as a correct method on all the relevant original examples. We exercised the following contrasts with the actual files.

| Task | Mistake | Original observation | Revised observation |
| --- | --- | --- | --- |
| 9 | Choose the direction of a shared correction from class counts alone | One negative example led both methods to lower the score | Equal class counts produce opposite loss slopes of +0.7 and −0.7. The score should decrease in the first case and increase in the second. |
| 12 | Drop any row containing a zero | Both cuts stayed at 4 | With a measured zero on labelled f8, the correct cuts are 4.5 and 4. The shortcut still returns 4 twice. |
| 12 | Use a strict comparison at the cut | All three predictions agreed for each channel | p4 has both readings equal to the original cuts. Both predictions flip if equality is excluded. |
| 15 | Choose the first candidate tied on the primary score | Both methods picked logistic regression | Eight candidates score 2/4. The first scores 0.25 on the secondary measure and logistic regression scores 0.75. Reversing the table preserves the full decision. |

The [frozen requirements](requirements.json), [original observations](original.json) and [revised observations](review.json) also cover seven other criteria. A separate reader inspected the full text and the author recorded those judgments with independently recomputed cases. A separate solver worked from only the student files. Reviewers used separate contexts within the same model family. The comparison was a targeted review with known versions.

- **Questions 1–4** connect the effect of changing units to actual neighbor decisions, threshold equality, class counts and the maximum possible training accuracy for two representations. Equal inputs with conflicting labels limit a deterministic classifier to 6/8. Adding a missing-value flag raises the ceiling to 7/8. For question 1, Q and R also tie when the scale is 1.5. P is closer then. At 3 the nearest points P and R tie and the rule selects P. The answer changes only above 3.
- **Questions 5–8** connect log loss and its slope to an actual update, require all cost-minimizing thresholds, distinguish copying a column from rescaling it, compare two split criteria and recover a remote RBF score from the fitted intercept. At the two cost optima, accuracy is 3/4 in both cases and the sets of errors differ.
- **Questions 9–11** replace repeated fitting on the same sensor table with a two-coordinate experiment, a delayed-label repair and a grouped search. In the supplied run, increasing the forest from 5 to 31 trees reduced accuracy from 7/8 to 6/8. Boosting stayed at 8/8 while probabilities changed. These figures describe one small split.
- **Questions 12–15** ask students to select a measurement under a changed cost, design a reflection-invariant feature, return eligible gallery IDs in query order and propose a shift-invariant feature for a new speaker. The two half sums and their difference both yield 0 false negatives and 2 false positives in the digit example. On the synthetic speech data, the mean pitch and the end-minus-start feature score 6/12 and 11/12 across held-out speakers. A future utterance by a known speaker requires a different validation design and timing data.

## Evidence and scope

The [KOAI syllabus](https://kitpa.org/koai/syllabus) and [revised 2027 rules](https://kitpa.org/storage/e5dbe414-607d-4d7d-ae10-eb19697303c8.pdf) inform scope. The [2026 publication](https://kitpa.org/files/36) is high-school study material. The [example set](https://kitpa.org/storage/c4016751-0e2c-4548-ab70-ecec994e8f8d.pdf) informed choices about tracing, comparisons and written justification. Questions 12 and 14 adapt decisions from IOAI 2025 [Antique](https://github.com/IOAI-isc/IOAI-2025/blob/39558e9a639d170bd92de91958fcdc915f670463/Individual-Contest/Antique/Antique.ipynb) and [Restroom Icon Matching](https://github.com/IOAI-isc/IOAI-2025/blob/39558e9a639d170bd92de91958fcdc915f670463/Individual-Contest/Restroom/Restroom.ipynb). The local tasks use a signed target and supplied vectors. The original tasks have broader requirements. Consult [CS229 notes](https://cs229.stanford.edu/notes2020spring/cs229-notes1.pdf) and the scikit-learn guides on [SVMs](https://scikit-learn.org/stable/modules/svm.html), [ensembles](https://scikit-learn.org/stable/modules/ensemble.html) and [validation](https://scikit-learn.org/stable/modules/cross_validation.html).

The [revision record](revisions.json) separates the retained theory draft, the transfer draft returned for corrections and the final candidate. Only the last went through the course controller. The local development run used frozen probes, recorded responses and a separate current review. Its prerequisite replay used internal course inputs. The private checkpoint design and source snapshots are outside this branch. The shared plan and other weeks are unchanged. No reserved labels were reopened. The [verification summary](verification.json) distinguishes recorded reviews, calculations, controller tests and rendering checks.

The plan allocates 120 minutes in class and 570 minutes outside class, including feedback and retries. Questions 4, 14 and 15 carry the most pacing risk. Check the partial tree trace, the first eligible match and the proposed speech split before spending time on implementation. Actual pacing, learning gains, future test accuracy and equivalence to a domestic middle-school exam remain unmeasured.

## Reproduce the recorded comparison

Run from the repository root with Python 3.12. The first command checks the revised record. The optional second section reconstructs the original snapshot in a new temporary directory in a clone containing the original commit. Expect exit 0 for the revised record and exit 1 with named gaps for the original.

```sh
d=reviews/week04-revision-20261212
python3 -B tools/lesson_contrasts.py --root . --requirements "$d/requirements.json" --review "$d/review.json"

base="$(mktemp -d)"
git archive edc78f70fdd15e711b21979635cfef6d09eed576 lessons/week04 | tar -x -C "$base"
mkdir -p "$base/$d"
cp "$d/requirements.json" "$d/original.json" "$base/$d/"
python3 -B tools/lesson_contrasts.py --root "$base" --requirements "$d/requirements.json" --review "$d/original.json"
```

The checker reads raw hashes, cell IDs, roles, coverage and recorded outcomes. It cannot verify the reviewer’s identity, infer the meaning of text or run a lesson. In an invariance case the second field named `wrong` holds the transformed control. Inspect the actual decisions and rerun the notebooks separately.

## Test environments

The work branch contains the six lesson files, the evaluation tools, their tests and these records. The development-only notebook runner used in the cloud stays outside the branch. Its full regression counts are reported separately. Three tests against the unmodified execution layer require Jupyter transport that this host could not open. All notebook outputs and numerical checks described here were produced in fresh local Python processes. No private device labels or deployment configuration are included.
