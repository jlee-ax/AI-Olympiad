# Grace maintainer bootstrap

This initial setup is deliberately dormant. The public control issue is
[#16](https://github.com/jlee-ax/AI-Olympiad/issues/16).
Neither a control comment nor a pull request can execute the privileged
controller until the observed GitHub workflow IDs and exact approved active
main ruleset ID/timestamp have been pinned and separately reviewed, both
issue-comment workflow guards and script guards are explicitly enabled, and
the main-only protected environment and GitHub App installation scope have
been independently verified. This bootstrap does not change repository settings,
grant access, use App credentials, or modify learning materials. The validator
test entry point uses synthetic IDs only in temporary isolated, unprivileged
fixture copies while the production controller is disabled.

Ordinary maintenance candidates are restricted to top-level harness source and
native test files under tools/ and tests/. The gate excludes CI, policy,
curriculum, lesson materials, notebook-validation and dispatcher controls.
It verifies the immutable exact base, candidate tree and manifest, preserves
historical executable identities, checks a GitHub-signed App-authored commit
and receipt, and requires an exact owner merge command following separate
approval. A single SHA-bound squash operation is followed by token revocation
and bounded independent readback; no automatic merge or retry is permitted.

Required check proposal: course, notebook-validation and test-validator,
all GitHub Actions integration 15368; strict up-to-date, pull request
required, zero required reviews, no bypass, no forced updates or deletion.
The globally required course job retains its existing material-only path,
but the privileged gate requires evidence of every full regression step for
ordinary source/test candidates. Two legacy lesson check workflows are
path-filtered and have colliding names; they are not global required checks.

The notebook-validation job always runs real kernel controls. Changed
published weeks run each affected notebook independently in a fresh,
networkless, unprivileged container after installing a hash-locked dependency
set on a digest-pinned Python image. Gate changes additionally exercise all
three published Week 5 notebooks. If change selection cannot be established,
all currently published weeks run. Original notebook bytes must remain
unchanged, no reserved execution-suppression tags are allowed, all nonblank
code cells must execute without errors, and only paths, hashes and cell counts
are reported. This validates execution, not educational quality or numerical
pedagogy. Workflows have a read-only token, no App-key environment, and do
not upload executed notebooks or teacher outputs.

GStack uses a native Python unittest/Node test dispatcher with explicit
dependency mappings. Unmapped changes remain NOT_READY rather than
being represented as verified; GitHub hosted checks are distinct gates.
