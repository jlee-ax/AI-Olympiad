# Grace maintainer bootstrap

Control issue [#16](https://github.com/jlee-ax/AI-Olympiad/issues/16) is reserved
for exact owner commands. The observed workflow IDs are course 424856905,
notebook-validation 466489671, and test-validator 466489672. Main protection
ruleset 30403183 was created and verified separately with all three required
checks and no bypass. Its exact updated timestamp is pinned in the controller.
The protected environment is restricted to main and holds the App key only
at environment scope. The normal pull-request workflows are unprivileged
and never receive that key. Activation is proposed by this setup PR; it
cannot execute until the owner separately approves and merges the exact
reviewed SHA. The native validator runs tests against the actual configured
identity values, not synthetic bootstrap IDs.

Ordinary maintenance candidates are restricted to top-level harness source and
native test files under tools/ and tests/. The gate excludes CI, policy,
curriculum, lesson materials, notebook-validation and dispatcher controls.
It verifies the immutable exact base, candidate tree and manifest, preserves
historical executable identities, checks a GitHub-signed App-authored commit
and receipt, and requires an exact owner merge command following separate
approval. A single SHA-bound squash operation is followed by token revocation
and bounded independent readback; no automatic merge or retry is permitted.
When the REST pull-request response omits merger identity or merge commit SHA,
a unique GitHub-generated merged issue event must independently prove the
exact actor, SHA, links and timestamp. Conflicting present metadata, ambiguous
or incomplete history, or any mismatch in the commit tree, sole parent,
signature, current main or approved ruleset remains a failure.

Verified required checks: course, notebook-validation and test-validator,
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
