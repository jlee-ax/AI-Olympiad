# AI Olympiad

![Towards the International AI Olympiad](assets/readme/towards-international-ai-olympiad.png)

Build Korean AI Olympiad lessons that let middle-school students choose a method independently, explain their reasoning and test it when the input changes. The harness connects student work, separate teacher guidance, executable checks and independent review.

## Confirmed course inputs

Middle-school learners with basic coding; **ten weeks, one 120-minute class each week**. These are user-specified inputs. Required and optional outside work remain separate. The earlier 240-minute schedule is superseded.

The [Korean student plan](curriculum/student-plan.html) and [curriculum contract](curriculum/contract.json) pin 60 topic rows. The [2027 official revision](skills/references/workflow.md#competition-scope-and-confirmed-course-inputs) differs from this coverage. Download the HTML and open it locally to follow the weekly links.

The [published weeks](lessons/) contain class and study materials plus separate review banks for [Week 1](lessons/week01/review/), [Week 2](lessons/week02/review/), [Week 3](lessons/week03/review/) and [Week 4](lessons/week04/review/).

## Start here

For a quick inspection use the [weekly guide](tools/lesson-check.md). These commands only read local files.

```sh
python3 -B tools/lesson.py --week 4 --plan
python3 -B tools/lesson.py --week 4
```

The second command includes the brief. Use the first alone before opening a draft. Use `--scope review` to select just the bank or `--against ../previous` to locate changes.

- Choose a [skill](skills/README.md).
- To generate and verify candidates across the ten-week curriculum, start with `node tools/course_generate.mjs plan` and follow the [controller and evidence requirements](tools/course-generation.md).
- Read the [concrete specification](skills/references/quality-specification.md) and relevant entries in the [16-criterion catalog](skills/references/criteria.json).
- Review theory with the [notation, derivation, diagram, algorithm and comprehension rubric](skills/koai-evaluate/references/theory-explanation.json).
- Use the [20 unit specifications for Weeks 1, 2 and 4](skills/koai-evaluate/references/unit-specifications.json) for prerequisite tasks, theory/noncoding/coding/assessment behaviors and existing time placement.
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
