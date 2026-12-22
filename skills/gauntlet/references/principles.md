# Review principles

The lenses every seat uses. Order of importance: correct, safe, holds at the expected load, tested, fast, lean. Find the expected load in the repo (README, deploy config, how it is called) and say which load you assumed.

## Approach: is this the right change?

- **Intent vs diff.** State the intent in one sentence from the PR body, issue and commits. Does the diff do that, all of it, and nothing else?
- **Root cause or symptom.** A fix in one caller while the shared function stays broken is a symptom fix. So is a retry around a race, or a null check around a value that should never be null.
- **Right layer.** Logic duplicated in the client that the server owns, or validation that only the UI enforces.
- **Simpler path.** Does the codebase, the standard library or an installed dependency already do this? Name the path.
- **Scope creep.** Unrelated refactors, renames or formatting mixed into a behavior change make the behavior change hard to review and revert.
- **Buried contract change.** A changed API shape, status meaning, event payload, schema, config key or CLI flag inside a feature PR needs its consumers named and, usually, its own PR.
- **The spec is a vision, not a list.** Where the spec is silent, judge by what a reasonable user expects. Silence is not permission.

## Bugs

- Edge inputs: empty, zero, one, negative, the last item, duplicates, very long, unicode, null or undefined, NaN.
- Boundaries: `>` vs `>=`, inclusive vs exclusive ranges, pagination ends, off-by-one in loops and slices.
- Time: time zones, DST, server clock vs user clock, timestamps in seconds vs milliseconds.
- Money and units: floats for money, rounding mode, mixed units (feet vs meters, cents vs dollars).
- Callers: when a signature, return type or behavior changes, grep every caller. A return type change (Decimal to float, list to generator, sync to async) breaks callers silently.
- Error paths: what happens when the dependency throws, times out, returns partial data, or returns an empty success?
- State: order of writes, partial failure halfway through, retries that are not idempotent, cleanup that never runs.
- Concurrency: check-then-write races, shared mutable state (including mutable default arguments), the same work done by every process.

## Risk

- **Security at trust boundaries:** injection (SQL, shell, template, path), missing authorization checks, secrets in code or logs, SSRF, unsafe deserialization, weak randomness for tokens, unvalidated user input.
- **Data loss:** swallowed errors, writes without a transaction, destructive migrations without a path back, deleting before the replacement exists.
- **Rollout:** migrations that break the running version during deploy, feature flags with the wrong default, caches that keep serving old shapes.

## Scale

Fine for one user, wrong for many: a query per item (N+1), O(n²) on input that grows, lists or caches that only grow, per-process state that must be shared, unbounded retries, work in a hot loop. Big slowdowns are findings. Small wins are follow-ups.

## Tests

- Risky new logic (a branch, a parser, money, security, data writes, a bug fix) needs a test that fails when the logic breaks. One good test beats coverage.
- Tests that cannot fail: a mirror assertion (the expected value is computed by the code under test), assertions only on mocks, assertion-free tests, `assert True`, snapshot-only tests of logic.
- Change detectors: tests that fail only on intentional decisions (a constant's value, exact wording) and sleep through bugs.
- Test your own contract, not the framework's.

## Lean

Every extra line must be read, tested and fixed later.

- **delete:** dead code, unused options, speculative features, commented-out code.
- **reuse:** the repo already has this helper (name the path).
- **stdlib / platform:** the language or platform already does it; a new dependency for a few lines.
- **yagni:** an abstraction with one implementation, config nobody sets, a wrapper that only forwards.
- **merge:** near-copies that must change together.
- **split:** one function doing unrelated jobs. Split by job, never by line count.

A shortcut that carries a comment naming its limit is a decision, not a finding, unless the expected load already crosses that limit.

## Guidelines

Read the repo's rules from the **base branch**, not the PR's copy: a branch behind main misses rules merged since. Cite the rule with a permalink to its line at the base SHA. The repo's rules beat the surrounding code: never copy a pattern the rules forbid.

## Classify every finding

| Field | Values |
|---|---|
| kind | bug, risk, scale, missing-test, approach, contract, guideline, anti-pattern, slop |
| severity | **must** (bug, security, data loss, breaks at expected load), **should** (risky code without a test, real slowness, duplication, guideline break), **follow-up** (worth doing later, not blocking), **nit** (only in the user's own work, or when config allows) |
| evidence | **PROVEN** (a failing test, a repro command, a surviving mutation, a screenshot) or **JUDGEMENT** (reasoned from the code; say what would prove it) |

## Not findings

Style taste, "consider", vague worries, renames you would prefer, praise padding, anything without a concrete case, and nits on other people's PRs unless config says otherwise.
