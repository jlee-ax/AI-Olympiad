# Check a lesson or review bank

A learner should be able to choose a method on unfamiliar input, show why it works and explain what would change the decision. Start from that decision and the next place students need it. Teach the definition, assumptions, derivation, worked values and a changed condition that exposes a likely error. Preserve student-written code and require a result on unfamiliar input. Remove a repeated activity only when the prerequisite, practice, assessment and feedback still work without it.

## Choose one entry point

Run from the repository root. Run `python3 -B tools/lesson.py --help` for available options. Choose a week from the reference curriculum (1–10) before using commands with `--week`:

```sh
printf 'Curriculum week (1-10): '; read -r WEEK
```

Each command below stands alone once the selected week is set. Use `--plan` for any registered week; inspect existing materials separately. Missing selected materials produce a blocker rather than a new lesson. Week-specific examples and checks elsewhere in the documentation refer to their stated material or test case, not a limit on which week you can select.

| Need | Command |
|---|---|
| Decide what to teach before reading a draft | `python3 -B tools/lesson.py --week "$WEEK" --plan` |
| Inspect the existing lesson and its separate bank together | `python3 -B tools/lesson.py --week "$WEEK"` |
| Inspect just the class and required study notebooks | `python3 -B tools/lesson.py --week "$WEEK" --scope lesson` |
| Inspect just the extra practice set | `python3 -B tools/lesson.py --week "$WEEK" --scope review` |
| Locate changes against a previous checkout | `python3 -B tools/lesson.py --week "$WEEK" --against ../previous` |
| Review the existing evidence for a release decision | `python3 -B tools/review_preflight.py --root . --evidence-dir checks --summary` |

The weekly check includes the brief. It reads the pinned plan, week budget, prerequisites, direct later uses, explanation floor, upper limit, source links, transfer interface and exact assessment text from the student plan. Check current sources before adopting the scope. See the [dated scope discrepancy](../skills/references/workflow.md#competition-scope-and-confirmed-course-inputs).

Use `--root PATH` for a separate checkout with its own curriculum. The weekly reader needs Python 3.10+ and the standard library. It neither executes notebook cells by default nor creates any records. The [course controller](course-generation.md) generates candidates. The [joined check](review-preflight.md) requires actual recorded evidence. Neither generation nor approval is necessary to inspect a manuscript.

## What Actions checks

[Course harness regression](../.github/workflows/course-harness.yml) keeps one `course` job on pull requests and pushes to `main`, `codex/course-generation-harness-*` and `codex/lesson-harness-*`. It compares the full local Git history. For a pull request it checks both the branch changes and the merge result. The Week 1 and Week 2 delivery workflows still run independently.

- Ordinary additions and edits to weekly notebooks, handouts, teacher guides and review manifests get the static check for each affected week and scope. This job does not execute submitted notebook cells, install the evaluator or use Docker on this path. A broken pair or stale manifest fails the check. A passing result provides no private assessment or sign-off.
- Other paths, mixed changes, deleted files, unexpected file modes, course source dependencies, merge queues, new branches without a prior revision and incomplete comparisons keep the complete regression suite. This includes the original isolated Docker CLI test. An absent or invalid kernel image fails the job. A review bank lives under `lessons/weekNN/review/`. The top-level `reviews/` tree can supply live inputs to the controller.

Run `python3 -B -m unittest discover -s tests -p 'test_course_ci.py'` to exercise the routing with local Git histories and published material. These tests select the private path without executing it. The private runtime still requires the [pinned image](course-generation.md).

## Read the result

- Exit 0 means `plan_only` or `consistent` within the stated checks. Review warnings about missing tags or older formats before drawing conclusions.
- Exit 1 means `blocked` or `review_required`. The latter locates a change. Even a sound correction needs a fresh reading. Exit 2 means invalid data, path or invocation.
- `lessons/weekNN/*.ipynb` contains the taught route, including any legacy books. `lessons/weekNN/review/` is an independent set with a student book, a teacher book and a `review_manifest.json`. Automatic scope adds that set when present in either checkout. `--scope both` requires both. The checker takes counts from the actual set. The 15 embedded Week 4 exercises and the 15 extra items are separate.
- The lesson reader checks tagged prompts, response and solution placement, saved errors and marked answer copying. It compares mirrored prompts when supplied. A teacher guide and untagged activities still need direct reading. The bank reader recognizes the published layouts, verifies the available source and cell references, item ownership, student starter state, prompt/data agreement and recorded contrasts. The oldest layout supports fewer checks. New layouts need their own explicit mapping.
- Combined scope follows the published bank links into actual prerequisite, explanation and practice cells. Where the bank records comparison tasks, inspect their anchors and linked items. The Week 4 layout also points to earlier banks and a peer item. A changed pinned source lists the affected items. Judge the reasoning difference independently. The bank-only route can inspect its own pair without the rest of the course.
- `--against` lists changed cell IDs, relative order changes and changes to teacher text guides. It treats equivalent list and string encodings of the same cell source alike. It does not compare all notebook metadata, HTML, external assets, dependencies or manifest history. Use the bound reviews and source impact records for those. A changed cell is a review target. Its wording may be correct.
- Two additional checks read specific public examples. Week 2 recomputes the temporal validation scores, their class membership, F1 and tie-adjusted AUC. The historical teacher guide disagrees on class scores even though its AUC agrees. Week 4 recomputes the eligible-match IDs, row reversal and direction change, and checks that choosing the first tied row can fail. A changed table format or missing anchor needs investigation. Extend these checks only with a clear source, an independently solved failure and a valid neighboring case.

## Recheck a rewrite

For a rewrite, apply [the preservation and implementation procedure](lesson-preservation.md). Read the new `revision_signals` even during a first inspection. They mark executable responses, possible duration labels and concept headings to inspect. When no comparison was requested, the ordinary check has no information about earlier content. A clean run with starter functions can still leave all programming tasks unsolved.

## Spend reviewer time on the decisions

1. Read the source task and trace its decision to the lesson. Check the official year, division, actual input and output unit and any adaptation. Find support before first use. Preserve the class budget and keep mandatory study, optional support and any separate assessment distinct.
2. Solve the student prompt without the key or an answer-revealing hint. Record intermediate values, alternatives and any valid convention. Check a new case at a real limit, a change that should preserve the result and one that should change it. Find a plausible shortcut that fails. If both methods always agree, repair the example or narrow the claim.
3. Open the teacher key and trace the explanation, likely error and retry to that same decision. Try the feedback on the wrong approach. Check equalities by substituting the endpoint. Unchanged IDs cannot detect exchanged retry wording or a reversed inequality in prose.
4. Recheck dependencies after a change, including downstream tasks and any HTML actually delivered. Save independent findings and execution receipts against exact bytes. Keep prior results. Use [targeted repair](material-revision.md) for an actual defect and [the manual cycle](MANUAL-CYCLE.md) for handoff. A recorded pass needs the current evaluator and separate review.

## Optional local execution

After reading and trusting every selected book, add `--run-trusted` to the weekly check. Install the notebook imports, `nbformat` and `ipykernel` in the chosen Python environment. Each Python notebook runs from memory in its own fresh child process with a temporary working directory. A static blocker prevents execution. Missing dependencies, unsupported books, timeouts and incomplete execution are reported. The original notebook files are checked again after the batch. The command saves no notebook or cell output.

Code runs with the caller's permissions. Temporary directories do not provide a security boundary. Keep private assessments and untrusted code on the [isolated route](course-generation.md#configure-workers-and-the-kernel). This rehearsal checks execution only. It cannot certify the answer, replace a blind solve or establish how a student learns.
