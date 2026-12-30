# AI Olympiad

![Towards the International AI Olympiad](assets/readme/towards-international-ai-olympiad.png)

Open learning materials and a source-grounded course-development harness for AI Olympiad preparation, independent study and teaching. Lessons connect theory, worked examples, executable practice and independent problem-solving, with instructor solutions kept separate. They are designed to help learners choose a method, explain their reasoning and test it when the input changes.

## Learning materials

Browse the [lessons and review materials](lessons/). Lessons are organized in weekly directories, with class materials, self-study resources, separate instructor guidance and review banks (in `review/` subdirectories) where available. The published learning materials are written primarily in Korean and include executable Python examples. Learners and educators can use individual units according to their prerequisites, regardless of whether they are preparing for a competition.

<a name="confirmed-course-inputs"></a>

## Reference curriculum

The [reference course plan](curriculum/student-plan.html) and [curriculum contract](curriculum/contract.json) preserve the original KOAI 2027 middle-school course design: basic coding entry, **ten weeks with one 120-minute class each week**, and 60 topic rows aligned to the pinned IOAI 2026 syllabus. Required and optional outside work remain separate. These are design inputs for the reference course, not eligibility requirements for using this repository.

The [2027 official scope revision](skills/references/workflow.md#competition-scope-and-confirmed-course-inputs) differs from the pinned coverage. Download the reference plan and open it locally to inspect the schedule and source links; use the lessons directory above to find the maintained learning materials.

## How materials are developed

The [course-development harness](tools/course-generation.md) supports the following process:

- **Ground and design:** connect objectives to primary sources, prerequisite knowledge, worked explanations and distinct assessments.
- **Generate and validate:** use separate author, examiner and reviewer roles; run notebooks in fresh Jupyter kernels and compare teacher-reference results on unseen inputs, boundary cases and changed conditions.
- **Review and improve:** independently inspect the actual candidate and its evidence; record alternatives, rejected versions and revision decisions. Retain, revise or revert candidates according to the recorded checks and configured budgets.

These checks assess the material and its execution. Learner mastery and educational effectiveness require separate evidence.

## Start here

For a quick inspection of a lesson or review bank, use the [Lesson Validation Guide](tools/lesson-check.md). Run `python3 -B tools/lesson.py --help` for available options. Choose a curriculum week (1–10) to read its brief before opening a draft:

```sh
printf 'Curriculum week (1-10): '; read -r WEEK
python3 -B tools/lesson.py --week "$WEEK" --plan
```

If materials exist for the selected week, run the inspection separately to check the lesson and any available review bank along with its brief:

```sh
python3 -B tools/lesson.py --week "$WEEK"
```

These commands only read local files. Use `--scope review` for just the review bank or `--against ../previous` to locate changes. Inspection reports a blocker if the selected materials are missing or a check fails.

- Explore the [course development skills](skills/README.md).
- To generate and verify candidates across the ten-week curriculum, start with `node tools/course_generate.mjs plan` and follow the [controller and evidence requirements](tools/course-generation.md).
- Read the [quality specification](skills/references/quality-specification.md) and relevant entries in the [criterion catalog](skills/references/criteria.json).
- Review theory with the [notation, derivation, diagram, algorithm and comprehension rubric](skills/koai-evaluate/references/theory-explanation.json).
- Use the [unit specifications](skills/koai-evaluate/references/unit-specifications.json) for prerequisite tasks, theory/noncoding/coding/assessment behaviors and existing time placement.
- Inspect the [source-reading register](skills/references/source-readings.json), [research evidence](skills/references/evidence.md), and [evaluation protocol](skills/koai-evaluate/references/evaluation.md) for substantive decisions.
- Read the [state and CLI contract](tools/README.md) before recording decisions.

Skill references are read instructions. The CLI does not automatically load every Markdown file or prove that an agent read it.

## Inspect and plan

The static commands below use Python 3.10+ and the standard library. The full test suite also exercises the [course runtime](tools/course-generation.md) and [native evaluation adapter](tools/skill-evaluation.md).

    python3 -B tools/quality.py baseline
    python3 -B tools/quality.py evaluate templates/quality.json
    python3 -B tools/quality.py plan templates/quality.json
    python3 -B tools/workflow.py decide templates/workflow.json
    python3 -B -m unittest discover -s tests -q

The baseline command reads actual student HTML bytes, visible time allocations and scope rows. The quality tool independently calculates supported finite math cases, binds reviews to actual regions and dependencies, inspects source/research receipts, reports impact and suppresses exact repeated proposals. Its planner applies explicit priorities, finite budgets and the requested 30-minute checkpoint.

For a runnable schema demonstration, use the explicitly [synthetic quality bundle](examples/quality.json), its [bound workflow state](examples/quality-workflow.json), and [fixture receipt](examples/quality-receipt.json). These are not actual lesson or learner records.

The default quality bundle lacks lesson execution, semantic reviews and an agreed work budget. It remains incomplete. Non-design workflow decisions additionally require a current bound quality assessment; see the tool contract.

## Evidence and operating limits

A current source/review record is an accountable claim, not authenticated truth. Semantic correctness, educational suitability and learning effectiveness need their own evidence. The original inspection commands operate on supplied records. The separate course controller can invoke configured author and review workers and an isolated Jupyter kernel. A 30-minute checkpoint is a reported review condition, not a running timer.

The course controller writes candidates and evidence to a private run directory. It uses an explicit invocation and the configured workload and attempt budgets. No locally measured teaching gain is claimed. Material review checks planned workload and current evidence. Evaluator qualification is reusable by version and domain. For a located gap, follow the [notebook revision and verification workflow](tools/material-revision.md).

The earlier graph validator and illustrative graph/run/review files remain available for compatibility. They cannot justify a verified educational claim. See [third-party notices](THIRD_PARTY_NOTICES.md) for retained source/license information.

## License

Original project code and documentation are licensed under the [MIT License](LICENSE). Third-party materials retain their respective licenses and attribution requirements; see [Third-party notices](THIRD_PARTY_NOTICES.md). Third-party materials are not relicensed by this statement.
