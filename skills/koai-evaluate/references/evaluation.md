# Evaluation protocol

For operational definitions, exact objects and pass/fail/uncertainty handling, use the [quality specification](../../references/quality-specification.md), [criterion catalog](../../references/criteria.json), [unit specifications](unit-specifications.json), and the [theory explanation rubric](theory-explanation.json). Ten weeks and 120-minute classes are confirmed; keep diagnostic/calibration thresholds distinct from those fixed inputs.

Use this protocol for a named revision and a matched comparison. Record the actual scope, success criteria and budget for that run. Existing lessons and reviews retain their original scope. The [tool contract](../../../tools/README.md) defines serialized state. The [workflow reference](../../references/workflow.md) distinguishes the pinned plan from current official evidence.

## Check student work before reading the key

Solve the student task at an ordinary input and a decision boundary. Name the shortest plausible wrong approach and show an input that separates it from a valid solution. Check an intermediate value even when the score agrees. Test whether the feedback helps a student correct that particular mistake on a fresh input. State the limits of any check based only on tags, file identities or final answers.

For a complete evidence set, use the [joined inspection](../../../tools/review-preflight.md). It includes the contest comparison and the workflow decision. For a state alone, `python3 tools/workflow.py decide PATH` includes validation. Use `contest_depth.py` separately for focused diagnosis.

## Four levels of evidence

| Level | Claim examined | What passing does not establish |
|---|---|---|
| Records and traceability | References exist and artifact revisions, hashes, and evaluation context match. | Sources are substantively correct or goals are appropriate. |
| Technical and content correctness | Code executes in the stated environment and agrees with independently checked facts and solutions. | Students understand or can apply it elsewhere. |
| Pedagogical suitability | Evidence supports the fit of goals, prerequisites, explanations, practice, assessment, and workload for the intended learners. | Actual learning, long-term retention, or transfer. |

Learner outcomes and actual teacher effort fall outside the material review.

## Proposed checks

For each executed check, record the checker, artifact hash, versions of inputs/skills/criteria/evaluator/references, execution time, observation, and evidence location. Required checks and numerical thresholds must be agreed before use.

| Check | Observation required | Failure or unresolved condition |
|---|---|---|
| Authorization and scope | Connect the authorized request to materials, goals, and weeks. | No production authority; treating an unagreed target as settled. |
| Goals and sources | Link core goals and claims to source locations; distinguish official rules from instructional choices. | Applying the 2026 middle-school restriction to 2027, citing nonexistent official answers, or unsupported claims. |
| Current revision | Match the artifact revision/hash and full evaluation context to the review. | Reusing a pass after content, references, evaluator, or other relevant inputs change. |
| Reproducible execution | Run code/notebooks in order in a fresh environment with declared dependencies and data; inspect exit status and outputs. | Hidden cell state, missing files/dependencies, or no actual execution. |
| Content and answers | Check solutions through suitable independent references, manual calculation, or a separate implementation. | A generated answer is its own sole authority; multiple answers or ambiguous conditions remain unresolved. |
| Data and evaluation procedure | Check splitting, preprocessing, and metric calculation against the stated purpose. | Evaluation data leakage or mismatched denominators, labels, or metric interpretations. |
| Goal–assessment alignment | Explain which behavior each assessment evidences; distinguish recall/execution from explanation/transfer. | An application goal assessed only by term recognition, or success through copying a supplied answer. |
| Prerequisites and explanations | Supply or explicitly assume required concepts; connect example steps, explanations, and practice. | An unintroduced prerequisite or an omitted step changes what the task demands. |
| Workload and usability | Account separately for class, practice, homework, and review; inspect actual readability of materials and outputs. | Conflicting schedules, invisible formulas/outputs, or presenting estimated time as observed time. |
| Regression and completeness | Recheck affected solutions, assessments, references, and other dependent materials. | Changed explanations with stale code/solutions, or unexamined impact. |

The only serialized `check.status` values are `passed`, `failed`, and `not_run`. “Not applicable” is a human rationale or a proposed exclusion, not another status or a waiver for a required check. Unexecuted required checks remain `not_run`. Changing `required_checks` requires renewed criteria agreement, a new frozen baseline revision, and review evidence matching the changed context. Missing checks or stale evidence cannot support completion. Do not fill missing evidence with zero scores or passes.

## Pedagogical review

Initially record **observations, evidence, disagreements, and reasons for uncertainty**, rather than a weighted total. Before introducing a numerical scale, agree on each level's meaning and examples and calibrate reviewers.

| Dimension | Review question | Evidence required |
|---|---|---|
| Correctness and alignment | Are explanations, code, and solutions correct and do they address the agreed goals? | Independent checks and goal–material–assessment links. |
| Prerequisites and explanation depth | Are prerequisites confirmed, and is the amount of explanation justified? | Actual support and first-use locations, task and expected behavior. |
| Learner activity | What must students retrieve, explain, implement, or compare? | Activity and feedback design, including when answers become available. |
| Assessment interpretation | What ability does success demonstrate, and what does it not demonstrate? | Scoring rationale, independent solutions, and review of misconceptions and ambiguity. |
| Feasibility and workload | Can the material be used within agreed time, tool, and access constraints? | Execution records, actual artifact inspection and the planned workload ledger. |

[Biggs (1996)](https://doi.org/10.1007/BF00138871) supplies an alignment framework, not experimental proof of this agent architecture. [Karpicke and Blunt (2011)](https://learninglab.psych.purdue.edu/downloads/2011/2011_Karpicke_Blunt_Science.pdf) studied retrieval from science texts and motivates delayed assessment. [Chen et al. (2015)](https://repository.lboro.ac.uk/articles/journal_contribution/The_worked_example_effect_the_generation_effect_and_element_interactivity/12053721) supports examining how prerequisites and complexity affect explanation versus independent problem solving. None establishes the same effect in KOAI lessons or the benefit of a 30-minute agent cycle.

## Calibrate the evaluator

First test whether the evaluator detects actual errors without needlessly changing correct material. Tool-test records created at this stage are **synthetic metadata**, not completed lesson reviews or student performance.

Qualify each evaluator version and domain using the separate qualify operation in the [revision procedure](../../../tools/material-revision.md).

1. Prepare independently verified correct cases and errors with known locations and causes. Separate wrong answers, calculation/execution errors, leakage, year/scope confusion, ambiguous questions, and unsupported prerequisite assumptions. No lesson cases are produced in the current stage.
2. Keep error locations, reference answers, and severity in evaluation records hidden from the author. Put disputed cases in a separate set rather than treating suspicion as ground truth.
3. Require evidence identifying the error's cause and location, not just a right/wrong label. Measure missed errors and false rejection of correct cases separately.
4. Reverse presentation order and remove author cues to test judgment stability. Resolve disagreements using independent evidence or retain them as unresolved.
5. Separate cases used to revise the evaluator/prompt from final assessment cases. Scores on familiar cases alone do not establish general performance.

Blocking a synthetic record marked failed tests decision logic. Detecting an actually incorrect solution tests content evaluation. Success at the first is not evidence of success at the second.

Oak's [Aila evaluation case study (2025)](https://arxiv.org/pdf/2502.10410) reports improved agreement after expert feedback, but covers one question-quality criterion and limited human evaluation. It supports calibration and separate validation, not a claim that automatic approval is reliable.

## Compare bounded workflows

These are proposed experiments after agreement. Experiments that generate real teaching materials also require production authorization and are not running now.

| Candidate | Shared procedure | Change | Question |
|---|---|---|---|
| A: Strong single-pass baseline | Same goals, source investigation, separate author/reviewer, and outcome records. | Stop after initial authoring and one independent review. | What quality and total cost are achieved without iteration? |
| B: Bounded iteration | Same as A. | Add explicit hypotheses, measurements, and keep/revert decisions within an agreed budget. | Which confirmed gaps are repaired, missed or introduced? |
| C: Iteration with pedagogical criteria | Same as B. | Add goal–assessment alignment, prerequisite/workload checks, and calibrated pedagogical review. | Does the benefit justify the extra review cost? |

Provide the same initial materials, source bundle, request, goals, model version, and tool access to each candidate. Record total tokens, cost, elapsed time, and tool calls. Match total resource budgets even if call counts differ; otherwise report the quality–cost relationship. Budget values and iteration counts remain unset. Give the single-pass baseline the complete task description. Do not reserve useful task information for iterative candidates.

Blind candidate/model identities, use the same review criteria, and reverse output order. Separate criteria-development cases from final assessment cases. Report failures, rejected changes, regressions, and no-change outcomes, not only the best run. A changed goal or criterion starts a new baseline and comparison.

Apply the requested 30-minute checkpoint equally. Checkpoint counts and edit volume are not quality scores. No change is a valid outcome when there is no new evidence.

## Measures and unresolved values

| Measure | Recording method | Current status |
|---|---|---|
| Confirmed errors | Independently verified errors in baseline/candidate, severity, number inspected, and denominator. | No observations; tolerances unagreed. |
| Evaluator false passes/rejections | Missed known errors / error cases; rejected correct cases / correct cases. | Cases, sample sizes, and acceptable rates unagreed. |
| Review agreement/disagreement | Item-level judgments, evidence, reviewer differences, and uncertain ground truth. | No observations. |
| Net benefit of iteration | Content gaps resolved, healthy material changed, destructive deletions, and measured agent cost. | Minimum improvement and stagnation criteria unagreed. |

The [EEF/NFER ChatGPT lesson-preparation trial](https://educationendowmentfoundation.org.uk/projects-and-evaluation/projects/choices-in-edtech-using-generative-ai-chatgpt-for-ks3-science-lesson-preparation-2024-teacher-choices-trial) and [Aila evaluation](https://educationendowmentfoundation.org.uk/projects-and-evaluation/projects/aila-teacher-choices-trial) distinguish preparation time from material quality. Here the observable measures are material repairs, newly introduced defects and the measured cost of the editing run. Do not copy published effects into this project's targets or results. See the broader [evidence register](../../references/evidence.md) for additional mechanisms and counterevidence.

## Decisions and stopping

Without agreed criteria, this proposal cannot establish improvement or authorize production or recurrence. Once criteria are agreed, completion still requires every required check for the current artifact and evaluation context. A favorable average cannot offset known failure, stale review, missing evidence, or unresolved required disagreement.

A 30-minute checkpoint pauses for review; it does not schedule another run. Distinguish exhausted budgets, missing authority, failed dependencies, and agreed stagnation conditions. Do not invent stagnation counts or minimum gains. Report confirmed results, failed/unexecuted/unverified checks, and pending decisions.


## Theory explanation review

K16 operationalizes the user's theory requirement through T01–T05 and the unit-specific applicable checks. Register actual formula, derivation, diagram, algorithm and comprehension-task regions; inspect the original material and record independent per-check evidence. Review mathematical meaning with K06 and supported numerical cases with K07 separately. The CLI checks coverage, current fingerprints and recorded outcomes; it cannot understand a formula, diagram or algorithm explanation automatically. Missing student observations leave comprehension unobserved even when the prompt and answer rationale are suitable.

Use a known-good control and a material fault appropriate to each applicable check (for example, a changed denominator, mislabeled graph quantity or skipped state update). Current K16 subchecks must cover all registered regions. Preserve old reviews and cycles, using the last matching current-object record. A new failure or abstention cannot be discarded in favor of an older pass. See the concrete specification for the limits of DeFT and PRIMM as supporting sources.
