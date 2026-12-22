# Effort levels

The user picks how hard to try. Effort scales what runs, never how carefully findings are verified.

## Asking

Ask once, at the start, unless `review.effort` is pinned in config or the user already said. Pre-select `learn suggest`'s effort default when there is one. Suggested wording:

> How hard should I try to break this?
> - **Quick:** tests for the touched code at head vs base, one review pass, slop meter. A few minutes.
> - **Standard (recommended):** full unit suite, diff coverage, independent reviewers, up to 5 breaking tests, skeptic check.
> - **Deep:** standard + integration tests, mutation checks on every new guard, browser pass on UI changes, external reviewers.
> - **Full:** everything, frontend and backend: every suite, e2e, all viewports and a11y, load smoke, review loop until clean.

Scale the time estimate to the repo: if the full suite took 20 minutes in the gate output of an earlier run, say so.

## What each level runs

**quick**
- Tests for touched code only (see below), head vs base.
- One review pass with the correctness lens, solo.
- Slop meter, no judgment pass.
- Verify: re-read every cited line.

**standard** (default)
- The full unit suite plus build, typecheck and lint where the repo has them, head vs base.
- Coverage run and `diffcov`.
- Seats: approach, correctness, lean. Bot threads triaged.
- Breaker: up to 5 breaking tests aimed at the riskiest logic.
- UI: if frontend files changed, open each changed screen once at head and check the console.
- Slop meter plus judgment, and PR body claims checked against the diff.
- Verify: a skeptic pass over every finding.

**deep**
- Everything in standard.
- Integration suites the repo documents (`commands.integration`, a `test:integration` script, a Makefile target, an `integration/` directory with instructions).
- Mutation check on every guard, validation and bug fix the change adds.
- Seats: + guidelines and contracts; external reviewer CLIs if installed and allowed.
- Full browser pass, head vs base (`references/frontend.md`).
- Contract sweep across the whole repo: every file that declares or reads a changed route, key, status or schema.
- Verify: skeptic, plus rerun every PROVEN repro yourself.

**full**
- Everything in deep.
- Every test suite in every touched project, frontend and backend, plus e2e (`commands.e2e`, Playwright or Cypress config).
- Breaker adds boundary sweeps (seeded random inputs in a loop), failure injection (dependency throws, times out, returns partial data), concurrency (two calls at once), and a load smoke on hot paths (time 1k iterations at head vs base).
- Browser: every configured viewport, keyboard-only pass, a11y checks, dark mode, slow network, long content.
- One review seat per touched area (e.g. API, data layer, UI).
- Loop: after fixes or new evidence, rerun the seats until the verify pass finds nothing new (max 3 rounds; say if you stopped at the cap).
- Slop judgment over the PR body and commit messages too.

## Tests for touched code (quick)

Pick the smallest test set that exercises the changed files:

1. Test files changed in the diff.
2. Test files named after a changed file (`cart.py` to `test_cart.py`, `Cart.tsx` to `Cart.test.tsx`).
3. Test files that import a changed module (grep the import path).
4. Runner flags that do this for you: `jest --findRelatedTests <files>`, `vitest related <files>`, `go test ./<changed pkg>/...`, `pytest <test files>`.

State the set you picked. If it is empty, say the change has no tests near it; that is itself a finding at standard and above.

## Infrastructure

Integration and e2e runs use only local or ephemeral infrastructure the repo documents (docker compose, testcontainers, an in-memory DB). Tell the user before starting containers. Never point a run at shared staging or production without an explicit yes, and stop everything you started.
