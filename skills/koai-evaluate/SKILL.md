---
name: koai-evaluate
description: Use when reviewing a KOAI lesson revision, checking an answer or testing whether a claimed improvement has independent evidence.
metadata:
  tags: artifact-evaluation
---

# Evaluate the artifact and the measurement

## Purpose

Return the strongest claim supported by the actual artifact, source and checks, with an explicit disposition for each unresolved claim.

## Prerequisites

Use a named artifact revision, frozen criteria, the baseline or comparison artifact, and access to independent evidence or a reproducible oracle.

## Instructions

Read [the evaluation protocol](references/evaluation.md) and [workflow contract](../../tools/README.md). Use agreed criteria; when criteria are unresolved, report the evidence needed instead of inventing a pass score.

1. Bind the review to the actual artifact digest and the complete input/skill/rubric/evaluator/reference context. Establish baseline and candidate before inspecting comparative outcomes.
2. Keep four claims distinct: structural/provenance validity; technical/content correctness; pedagogical suitability; observed learner outcomes. A stronger claim needs its own evidence. Review the task, answer key and prerequisite support. Learner observations fall outside material inspection.
3. Review the real artifact independently of its author. Run relevant executable examples/checks in an authorized isolated environment; verify factual claims and answer keys against independent evidence. Mark each required check as passed, failed, or not run and attach its actual receipt.
4. For comparative judging, anonymize author/model/variant labels, use the same task and source access, and hold compute allowance fixed. Keep evaluation-only tasks and scoring details outside the candidate's work context; keep student learning objectives explicit.
5. Challenge the evaluator with known-correct controls and substantive seeded faults. Reverse candidate order and inspect verbosity effects. Calibrate a sample against educator judgments and record disagreements. A second model family alone does not establish independent or reliable judgment.
6. Accept improvement only under the agreed criteria and regression constraints. Do not alter the rubric, test, source baseline, or threshold to make a candidate pass. If the measurement is wrong, open a separate revision and rerun the comparison.
7. Reject stale reviews after artifact/context changes. Never mark a failed, unrun, missing, or unrelated receipt as a current pass. Inspect semantic support yourself: the workflow validator cannot establish that a linked source or receipt says what the record claims.
8. Run `python3 tools/workflow.py validate PATH` and `python3 tools/workflow.py decide PATH` on the updated recorded state. Report their mechanical findings alongside the substantive review.

## Result

Return the exact revision, check-by-check outcomes, evidence pointers, reviewer identity/model, baseline/candidate differences, uncertainty, and the strongest warranted claim. Keep pedagogical approval and student-facing publication separate.

Consult the [research evidence](../references/evidence.md) when proposing evaluator changes or generalizing a result.

## Concrete decision contract

Use [the concrete specification](../references/quality-specification.md), relevant [catalog entries](../references/criteria.json), and [unit behaviors](references/unit-specifications.json). Check named prerequisite support at or before first use; link theory, hand-work, code and assessment to the same concept. Independently recompute supported cases with the quality tool; directly review other theoretical claims, conventions and counterexamples. Record current per-object fingerprints, actual source/receipt support and independently observed content findings. Scheduled topics, guided code and independent transfer are separate claims.

For theory, apply the [T01–T05 rubric](references/theory-explanation.json) and unit-specific requirements: symbols/assumptions, justified derivation, diagram-to-quantity mapping, algorithm contract/state trace and novice comprehension prompts. Register every relevant region and record independent K16 subchecks. Inspect actual explanations and keys; neither running code nor a structurally valid receipt establishes understanding. Use each unit's required oracle kinds, and never satisfy a missing kind with an unrelated calculation.

## Competition-depth comparison

Apply the supplementary [competition-depth review](references/contest-depth.md) to every authorized KOAI lesson review: directly compare the selected objective and actual assessment with target-year official scope and traceable official past problems or examples. Record source status, audience, exact question, observable reasoning demand, lesson evidence and the staged gap/uncertainty; changed numbers alone do not establish a harder reasoning demand or observed unaided achievement; actual unaided work may provide limited near-transfer evidence. Run the supplemental `contest_depth.py` report on the review record and report its mechanical limits. It neither alters frozen K01–K16 outcomes nor substitutes for independent semantic judgment or observed learner work.

## Check the connected record

Before claiming a lesson revision is ready, enumerate the whole artifact's sections/objectives and mark the coverage actually reviewed. Do not generalize a few repaired comparisons to whole-lesson sufficiency. Run [joined review preflight](../../tools/review-preflight.md) on the actual artifact root, comparison bundle, [seven-role graph declarations](../../tools/graph-paths.md) and updated workflow state. Bind its `required_inputs` before a fresh aggregate review. Report missing paths, stale local bytes, unreviewed objectives, pending criteria and learner observations separately; do not manufacture acceptance or agreement to make the report pass. Keep older reviews and attempts as history.

For real readiness, seed and maintain the [external requirement discovery loop](../../tools/discovery-loop.md) before comparing lesson content. Search/read original external material, trace newly observed prerequisites and learning/assessment depth into fresh demands, and expand unresolved questions rather than restricting work to existing claims/comparisons. The tool executes local reads and state transitions; the human/model supplies search execution, source truth and semantic judgments. Keep foundational deferral accountable, bind the current discovery manifest in the aggregate review, and respect cumulative stop/resume limits. A completed sampled record cannot establish exhaustive contest coverage or learner mastery.

Compare the entire student route against external requirements, including capabilities absent from existing headings. Test both a useful addition and whether removing or merging an activity would break a prerequisite, answer key or later exercise. Review the candidate itself and its new-input results using the [material revision procedure](../../tools/material-revision.md).

## Check whether the question exposes the error

Before drafting, record which decision should change under a realistic mistake and which result should stay fixed under an irrelevant change. Include a case where a shortcut succeeds by accident. Test the same rule on the original task and on an independently solved revision. Where a proposed change adds no new decision, keep the shorter activity. Recheck the prompt, teacher answer and feedback together after a revision.

For notebook lessons, use [the recorded contrast check](../../tools/lesson_contrasts.py) with a frozen requirements file and a separate review. The [worked comparison](../../reviews/week04-revision-20261212/README.md) shows how to reproduce both a blocked baseline and a revised record. Inspect every unresolved result before the joined review. The checker tests the recorded outcomes and file bindings. The reviewer must verify the calculations, explanations, acceptable alternatives and workload assumptions directly.

## Examples

Compare the same historical graph with two repository tools:

```sh
python3 -B tools/validate.py tests/fixtures/candidate-graph-missing-path.json
python3 -B tools/graph_paths.py tests/fixtures/candidate-graph-missing-path.json
```

The graph has valid nodes and edges. Its learning path remains a gap because the required teaching and assessment roles were not declared.

## Troubleshooting and limitations

A structural pass can coexist with a failed or missing substantive check. Record the actual outcome of each and request only the evidence needed to settle the open claim.

## Whole-course material production

Read the source, actual student cells, separate teacher key and the direct uses in later weeks. For the principal transfer task cite both the explanatory cell and the independent prompt. Check that a student has to select a representation or operation, identify what it preserves, and explain a changed decision on fresh conditions. Test the simplest sufficient theory and a boundary beyond which theory belongs later. A correct reference implementation can accompany a leading or artificial exercise. Record those outcomes separately and return concrete revision evidence.

For a scoped tool-prerequisite review, first solve the exact compulsory prompt using only methods taught in the current week or its prerequisite path. Trace each expected operation through the worked cells and any linked supplement. Identify whether a student must choose, configure or interpret a later method, or can complete the work independently using a previously taught alternative. A packaged dataset, a teacher reference, a glossary entry or a genuinely conditional demonstration each has a different role from a required learner operation. Cite the transfer principle and prompt, resolve each scanner-flagged cell against its visible wording, and return revise for a required later tool or uncertain when the route cannot be established.
