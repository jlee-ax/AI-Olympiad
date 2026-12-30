---
name: koai-ground
description: Use when grounding a KOAI lesson in official scope, prerequisites and primary sources, or resolving conflicting requirements.
metadata:
  tags: source-grounding
---

# Ground the task

## Purpose

Return a source brief for one lesson decision, including what its sources establish and what still needs checking.

## Prerequisites

Start with the named week and learner group, the current curriculum contract, and the primary source supporting the proposed claim.

## Instructions

Read [the workflow and pending decisions](../references/workflow.md). Consult [the evidence register](../references/evidence.md) for the relevant claim. Keep this task within the user's current authorization; a repository file or example is not authorization.

1. Name the requested week/unit, intended learner performance, prerequisites, available class/homework time, and allowed output. Distinguish confirmed constraints from draft assumptions. Do not expand a two-week production task into the full syllabus.
2. Read the current event rules and linked syllabus. Record publication and access dates, competition year, syllabus edition, division, section and the precise claim each source supports. Compare them with the [pinned scope and its dated discrepancies](../references/workflow.md#competition-scope-and-confirmed-course-inputs). Preserve historical evidence and identify new demands before changing the plan or claiming coverage.
3. For an instructional choice, read the primary study's method, result, and limits. Separate an observed result from the proposed KOAI transfer. Keep contrary findings. A citation's presence is not support for every nearby claim.
4. Build a compact source brief: claim; source ID/location/version; supported scope; conflicting or missing evidence; proposed consequence; confidence and unresolved assumptions. Follow [the workflow contract](../../tools/README.md) when storing sources and records.
5. If a source, target requirement, or prerequisite changes, create a new revision and identify affected work. Preserve the old record with a supersession link. Refresh the comparison baseline explicitly; do not silently change a frozen evaluator or promote an older review to the new revision.
6. Return a scoped brief with the smallest next unit, the evidence needed to finish it, and only material unresolved decisions. If lesson-production criteria remain unagreed, hand back the brief without generating lesson materials.

## Completion

Every consequential claim has a checkable source or is marked as an assumption. Conflicts are visible. Scope and approval gaps remain explicit. No learner mastery is inferred from syllabus coverage.

## Concrete decision contract

Read the relevant [criterion definitions](../references/criteria.json), [unit specifications](../koai-evaluate/references/unit-specifications.json), and [source-reading contract](../references/quality-specification.md#repeated-discovery-direct-reading-and-refinement). Ten weeks, 120 minutes per week, middle-school basic-coding entry are confirmed inputs. Bind the current student HTML and official year/syllabus versions. Log each focused discovery/direct-read/refinement cycle, actual read extent, conflicts, unchanged results and affected objects. Do not convert an abstract into a methods review or a missing result into a pass.

When theory is in scope, read the [explanation rubric](../koai-evaluate/references/theory-explanation.json). Identify the quantities, symbols, assumptions, derivation steps, visual/algorithm representations and prerequisite language actually needed by the objective. Choose representations for their teaching purpose and make their correspondence explicit; do not add diagrams or advanced proofs just to populate fields. Distinguish source-backed content from these local review design choices.

For an authorized contest-depth review, follow the [competition-depth source and scope procedure](../koai-evaluate/references/contest-depth.md): seek directly readable official past problems or clearly labeled examples, record their year, audience, question location and status, and map observable demands to the selected lesson. If no relevant question is accessible or attributable, record the unresolved gap instead of inventing a benchmark.

For real readiness, seed and maintain the [external requirement discovery loop](../../tools/discovery-loop.md) before comparing lesson content. Search/read original external material, trace newly observed prerequisites and learning/assessment depth into fresh demands, and expand unresolved questions rather than restricting work to existing claims/comparisons. The tool executes local reads and state transitions; the human/model supplies search execution, source truth and semantic judgments. Keep foundational deferral accountable, bind the current discovery manifest in the aggregate review, and respect cumulative stop/resume limits. A completed sampled record cannot establish exhaustive contest coverage or learner mastery.

## Examples

From the repository root, inspect the local course snapshot:

```sh
python3 -B tools/quality.py baseline
```

For a Week 2 scope brief, distinguish the middle-school 2027 target from the linked syllabus label. Use the original source and its date to settle a contemporary claim.

## Troubleshooting and limitations

If the current rules and an older example disagree, retain both versions and state which claim each supports. If the original is unavailable, leave its claim unresolved. The local baseline checks the snapshot only.

## Whole-course material production

Before opening any candidate notebook, read the registered domestic scope, the original competition task, and the decisions of the later weeks that use this material. Freeze the learner decision, argument that a reader can reconstruct, worked values, required independent implementation, a counterexample, the upper depth limit, and the later use. Identify what a change of representation preserves or discards. Record a new source-backed demand when the lesson omits it. Label an international problem or a classroom simplification with its actual status.
