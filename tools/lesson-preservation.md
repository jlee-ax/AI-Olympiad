# Preserve depth and verify independent implementations

Use this procedure for a weekly rewrite that is supposed to preserve the taught work. An initial edition still needs the same evidence of teaching, implementation and review. Freeze the first complete edition before changing it. Compare the new full route with that edition and the last version that preserved the content. For intentional structural changes use the [revision engine](material-revision.md) and have the new route re-examined. Keep earlier checks, including unsuccessful ones.

## Freeze the learning requirement first

Start from each official task's stated input, required output and scoring rule. Read original code and solution cells separately. Identify adaptations, edition, division, precise locator, usage rights and claim limits. Connect the decision to a prerequisite and a later use. A short name or lesson count gives no evidence that the student can produce it.

For each pivotal idea, keep a trace to the actual learner-facing locations for all of the following.

| Evidence | An observation that should fail review |
|---|---|
| Object, axes, units, assumptions, formula and derivation | A library call or analogy replaces the argument, or a claimed bound loses a case. |
| Worked values with an intermediate calculation and a near counterexample | The method and a plausible wrong shortcut agree on every example. |
| A new decision before the result is shown | A tiny change of names or numbers reproduces the worked answer. |
| Student-written implementation and follow-up under an input change | A given loop, helper, result table, saved output or later cell has already done the assessed work. |
| Instructor solution, expected error, alternative methods and a retry | The partial credit conflicts with the prompt, or a tolerance changes a discrete decision. |

Use technical Korean headings naming the operation or mathematical relation. In the prose, specify which quantity is calculated, predicted or changed and under which condition. Read each heading and paragraph in context. A detector can identify a question mark. It cannot certify sound terminology, a proof or a natural sentence.

Design the classroom as a guided traversal of a full text. Name its start, stopping point, selected examples, submitted code and route to further work. Keep the explanations where they are first required. Define the boundary between a supplied demonstration and a learner implementation before writing helpers. Show comparisons in a shared table and reuse the same outputs and setup. Keep the entire reasoning chain in the required materials, including the assumptions that make an example work.

In a private ledger, count installation before first use, reading, reasoning, demonstrations, independent design and coding, execution, checking and retries. Account for overlaps explicitly. Report the effort of an unprepared route separately. If an overrun remains, ask for a scope or schedule decision. A shorter page count, a successful run and a time budget are different observations. Inspect every learning and teacher surface, including metadata, captions, HTML and print, for duration labels. Preserve quantities that belong to the problem.

## Run the read-only checks

Use Python 3.10 or later from a checkout containing these tools. The prior root must be a separate directory with the same week layout. Store private plans, completed submissions, keys and evidence outside the public lesson. All file references inside a receipt index are relative to its directory. Here is an example after preparing those records.

```sh
python3 -B tools/lesson.py --week 7 --scope lesson --against ../previous \
  --preservation-plan ../private/plan.json \
  --preservation-review ../private/reading.json \
  --implementation-index ../private/checks/index.json
```

Begin without the review and index. Give the reader the actual books, exports, diff, route, failure examples, script results and the returned `preservation.binding`. A change invalidates the reading. Use the implementation index for coding tasks. The ordinary inspection explicitly reports `not_checked` when no implementation record was read. With a requested implementation check an absent index remains pending.

Read the nested results. A blocker calls for repair. `preservation.review_recorded` means that the bound independent reading was recorded. `consistent_recorded_implementations` means the submitted replay records and case values agree. Even after these observations, a changed baseline remains `review_required` at the outer weekly check. The status retains the original scope of `--against` and does not decide publication. Pass the evidence and all outstanding findings into the existing [joined review](review-preflight.md). An unresolved approval, failed check, missing protected assessment or unmeasured outcome stays visible.

## Preservation plan

The plan fields are demonstrated in [the regression tests](../tests/test_lesson_preservation.py). Use `version: 1`, integer `week`, a real `author` and `baseline` mapping every primary notebook filename to its prior SHA-256. Keep `technical_headings` and `cover_companions` true for this type of rewrite. Enumerate the other top-level files in `companions`. The reader separately checks exports outside that directory.

* In `activities` give each required step an `id`, `phase` of `class` or `study`, a `book`, ordered `cells`, prerequisite step IDs in `after`, `required: true` and a concrete `observable`. Every student cell must occur exactly once and notebook order must be preserved. Reusing a result does not require assigning its source cell twice.
* Ordinary additions preserve existing nonblank lines. List every intentional substitution under `substitutions["notebook.ipynb#cell"]` with `before`, `after` and `reason`. The edit must match exactly once in order. The distinct reader checks whether meaning survived, particularly in broad substitutions. A move to an appendix cannot compensate for a missing primary cell.
* Student starters are frozen by default. `remove_hints` can record only the canonical reduction generated by `lesson_preservation.reduce_starter`. Bind the old and new source strings with `lesson_preservation.digest` and give the corresponding earlier `question` cell ID and a `reason`. This permits a label-only written answer, deletion of comment hints and deletion of a zero-only, unused response dictionary preceding a null return. It cannot insert code, new hints, a signature change or hidden metadata. Verify every required deliverable appears in the prompt.
* The reading records the `binding`, a distinct `reviewer`, overall `decision`, per-cell observations in `edits` and five `checks` covering theory, independent coding, wording, workload and assessment. For a retain decision supply the evidence and a counterexample tested for every axis. Keep negative judgments and uncertainty. Never have the editor certify their own revision.

## Implementation evidence

The [implementation tests](../tests/test_lesson_implementation.py) show a minimal replay, paired changes and failing controls. Keep the `implementation` object in the preservation plan. It can also be checked by itself with `tools/lesson_implementation.py --root . --plan IMPLEMENTATION.json --index INDEX.json`.

1. In `executions` map every primary notebook path from the repository root to `teacher` or the full list of executable response IDs. In `functions` map each assessed Python function name to its `student` and `teacher` paths, response `cell`, explicit `tolerance` and `paired: true`. Also set `paired: true` at the top. For tasks with no named function inspect the actual answer, predictions, executed outputs and new-input reasoning separately.
2. Solve from student material before reading the key. Freeze decisions that depend on unseen inputs before opening them. Preserve exact bytes and chronology. Test the blank books, instructor books and separately completed copies in fresh kernels. Keep solved copies free of outputs and change only response sources. Execute only trusted code here. Use the existing isolated service for untrusted inputs and private tests.
3. The index contains `plan_digest` from `lesson_preservation.digest(implementation)`, `reports` keyed by every notebook path and `tests` keyed by every function. A reference contains `file` and its `sha256`. Each report has the original `source` SHA-256 and an `original` run reference. Each student report also has `solved_book` and `solved_run` references. The run contains matching `sha256` and `after_sha` of the input book, `result: executed` and every nonempty code cell in order under `cells` with `ok: true` and `source_sha` of the actual UTF-8 source. Preserve the full raw logs as well. Missing or recomputed stale records must fail review.
4. Each referenced test includes `interface`, `cell`, `teacher_sha256`, the **completed** `student_sha256` and `cases`. Include distinct `normal`, `boundary` and `changed` inputs. Each case has `kind`, `input`, independently calculated `expected` and separate `teacher` and `solver` objects with `actual` and `unmodified`. At least one later case uses `same_as`, and another uses `differs_from`, each pointing to an earlier zero-based case. Check complete results, including positions, ties, identifiers, order, masks and parameter changes. Use integers for discrete reference values and finite floats only for measured quantities. Threshold decisions are discrete even when their input is a float.
5. Check a plausible faulty implementation, a stale log, an unchanged stub and a repeated input. Record device, command, source, data and environment versions. These checks inspect the consistency of submitted evidence. They neither run submissions nor authenticate authorship, the generator or the oracle. Independently reproduce material claims, verify rendering and keep private acceptance and learner performance separate.
