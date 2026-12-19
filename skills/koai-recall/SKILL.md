---
name: koai-recall
description: Use when resuming KOAI work to recover current evidence, identify superseded reviews and avoid repeating the same attempt.
metadata:
  tags: workflow-recall
---

# Reconstruct current state

## Purpose

Return a version-bound handoff for the next worker, including unresolved conflicts and previous attempts relevant to this exact input.

## Prerequisites

Start with the saved workflow JSON, the requested topic and access to the source files that support its active records.

## Instructions

Read [the workflow contract](../../tools/README.md). Scope retrieval to the requested project, topic, and period. Use the user's supplied state capsule when it is sufficient; do not mine unrelated conversations.

1. Read the active records in the current joined report. For a targeted lookup run `python3 tools/workflow.py recall PATH --query "TOPIC"`. It also validates the state. Lexical matches cannot establish semantic equivalence, truth or completeness.
2. Read each consequential source pointer and the current artifact. Distinguish a past decision, an observed result, a proposed rule, and a learner observation. Do not turn a past agent assertion into a verified fact.
3. Check supersession, source versions, current requirements, and the complete context fingerprint. Exclude superseded records from current recommendations while preserving them as history. Report competing unsuperseded records as a conflict; do not silently choose the most recent wording.
4. Before repeating work, inspect prior accepted and rejected attempts under the same inputs, skills, rubric, evaluator, and references. Reuse unchanged verified work. A changed source or a newly discovered defect can justify another attempt; record the difference.
5. Treat paraphrased duplicates as candidates for review. The current tool does not establish semantic equivalence. Do not merge distinct concepts or erase negative results to simplify retrieval.
6. When recording a correction, append a source-linked replacement and explicit supersession relationship. Recheck any review whose inputs changed. Do not edit the evaluation baseline merely to preserve a passing result.
7. Return a short capsule: current goal/scope; artifact and review revisions; applicable decisions; relevant failed attempts; stale/conflicting evidence; next justified action.

## Completion

Every reused conclusion traces to its source and current scope. Missing or unavailable evidence is marked as such. A retrieved memory does not authorize lesson generation, recurring execution, or publication.

Compare supersession and fingerprint-based reuse with simpler records before expanding storage; their local benefit remains unverified.

## Concrete decision contract

Use [selective impact and duplicate-work rules](../references/quality-specification.md#selective-impact-and-duplicate-work). Run the quality impact query for changed source/claim IDs. Reuse current per-object content reviews when their actual region and relevant source meaning/version are unchanged; an access-time-only refresh is not a reason for global rewriting. Preserve rejected/no-change attempt keys. New action, hypothesis or evidence is an explicit change, not a paraphrase-based automatic merge.

Quality bundles use last-appended selection per criterion/object review and per claim research cycle, while workflow records retain their separate explicit supersession rules. Report historical records without letting them veto a current replacement, and never search backward for a pass after a newer failed, abstaining or stale record. Compare actual linked theory/practice/code/assessment and explanation regions, including declared upstream content, before reusing a fingerprint.

## Examples

Inspect the bundled synthetic state from the repository root:

```sh
python3 -B tools/workflow.py recall examples/workflow.json --query reference
```

The matching record is `evidence:synthetic-fixture`. Its source says the fixture represents a check. A handoff must preserve that qualification.

## Troubleshooting and limitations

If a recalled source or artifact changed, mark the affected record stale and recheck its evidence. An empty lookup does not establish that the topic was never studied.

## Whole-course material production

For a course run, retrieve the exact previously accepted notebook, its basis, rejection history and actual prerequisite material. Compare both the artifact digest and the evidence revision. Return the earlier course decision and recorded alternative when available. An accepted version under an old prerequisite, source or assessment needs a fresh decision on the affected path. Preserve prior versions.
