---
name: gauntlet
description: Adversarial code review that tries to break a change (its approach, code, tests, UI and slop) at an effort level the user picks (quick, standard, deep, full). Runs each stage solo or with independent reviewer agents, runs tests at head and base so only new failures count, measures diff coverage, writes breaking tests, mutates guards, drives a browser on frontend changes, triages bots already on the PR, and learns from the user's corrections. Use for "review this PR", "review my branch", "review the diff", "try to break this", "re-review after the push", or /gauntlet.
---

# Gauntlet

Review a change as the engineer who gets paged when it breaks. Assume it is broken until the evidence says otherwise, then try to prove it: run it, test its edges, mutate its guards, open its screens. Order of importance: **correct, safe, holds at the expected load, tested, fast, lean.**

## Hard rules

1. **Lessons win.** Read the lessons (step 0) before anything else. Where a lesson and this file disagree, follow the lesson.
2. **Read-only on the user's checkout.** Work in scratch worktrees. Never stash, reset, commit, push, or switch the user's branch.
3. **Nothing leaves the machine without a yes.** The default deliverable is a local report. A pending PR review is posted only when config or the user asks, and only after the user says yes to that post. Never submit, approve, merge, or enable auto-merge.
4. **No case, no finding.** Every finding names a concrete input or state that leads to a wrong result, and is verified in the source at the head commit.
5. **Numbers come from commands you ran.** Never invent test counts, line numbers, ticket IDs, or reviewer names. Say what ran and what didn't.
6. **Breaking tests stay in scratch.** Tests you write are evidence and an offer, never commits.
7. **No real credentials.** Use test accounts from the repo's seeds or fixtures, or ask. Never point a dev server at production.

## Harness

Below, `gauntlet` means `<this skill's dir>/scripts/gauntlet.py` (executable; prefix `python3` if the exec bit was lost). Write the full path in every command: shell variables don't persist between tool calls, and zsh doesn't word-split a `$VAR` holding `python3 <path>`. Needs Python 3.11+ and git; `gh` is optional. Every subcommand prints JSON.

| Command | Use |
|---|---|
| `gauntlet config --repo R` | merged config: defaults < `~/.config/gauntlet/config.toml` < `R/.gauntlet.toml` |
| `gauntlet learn list --repo R` / `learn suggest --repo R --repo-name N` | lessons, and changes proposed from past runs |
| `gauntlet worktrees --repo R --base origin/main (--head REF \| --pr N) --into S [--seat breaker]` | head + merge-base checkouts, plus a private pair per writing seat; refuses to reuse a checkout at another commit; `--clean` removes all and lists discarded files |
| `gauntlet detect --repo R --base B [--head H] [--pr N]` | test/coverage/e2e/dev commands, frontend stack, change groups, bots and reviewer CLIs |
| `gauntlet gate --cmd C --head-dir D --base-dir D2 --out S` | run at both; `new-failures` belong to the change |
| `gauntlet diffcov --repo R --base B --head H --report F` | coverage of changed lines (lcov, Cobertura, coverage.py, Istanbul, Go) |
| `gauntlet mutate --file F --line N --op boundary\|negate\|replace\|delete --cmd C --cwd D` | `survived`: no test guards that line; `invalid`: didn't compile; `did-not-run`: test command not found |
| `gauntlet anchor --repo R --base B --head H path:line ...` | is the line in the diff (a valid inline-comment anchor)? |
| `gauntlet slop --repo R --base B --head H --prose body.md` | slop candidates on added lines and prose |

Omit `--head` to review uncommitted work in the working tree. In a repo with no remote, use the local branch as base (`--base main`).

`gate` verdicts: `pass`; `new-failures` (the change's fault); `head-broken-unparsed` (head fails, base passed, no test ids parsed: read the log); `inherited-failures` (the same tests fail at base); `did-not-run` (the command was not found or produced nothing readable: fix the command, never report it as a result).

## Procedure

### 0. Load memory

Run `config`, `learn list` and `learn suggest`. Follow every lesson. If there are suggestions, show them in one short list and apply one (edit the TOML or merge lessons) only when the user says yes to it. See `references/learning.md`.

### 1. Pin the target

- **What:** a PR, branch, commit range, or uncommitted changes. Nothing named: uncommitted changes, else the current branch against its base.
- **Whose:** the user's own (deliver a fix list) or someone else's (report, and optionally a pending review).
- **Re-review?** If this target was reviewed before (runs log, or earlier review comments by the user), review the old head to the new head, give every earlier finding a status (FIXED, STILL, CHANGED), then look for new findings.
- Record the head SHA, base, merge-base, size, CI state and existing reviews. Then make worktrees with `worktrees`.

### 2. Ask for effort

Unless config pins `review.effort` or the user already said it, ask with your question tool (AskUserQuestion in Claude Code), or in plain text if you have none. Offer the four levels below, each with one line on what it runs, and pre-select the learned default. When agent modes are `auto` and you can spawn subagents, ask in the same call whether to use independent reviewer agents or review solo, with `auto`'s choice marked recommended. Say that independent agents cost several times more and mostly add corroboration on small diffs.

| Stage | quick | standard | deep | full |
|---|---|---|---|---|
| Approach | intent vs diff | + simpler path, contracts touched | same | same |
| Gates | tests for touched code, head vs base | full unit suite, build, typecheck, lint | + integration suites | + every suite, frontend and backend, e2e |
| Coverage | none | diff coverage | diff coverage | + changed files missing from the report |
| Review seats | one pass | correctness, lean | + guidelines and contracts, external CLI reviewers | + one seat per area; loop until verify finds nothing new |
| Break | none | breaking tests for risky logic (up to 5) | + mutation check on every guard the change adds | + boundary sweeps, failure injection, concurrency, load smoke |
| UI/UX | none | open each changed screen once at head | full browser pass, head vs base | + every viewport, keyboard only, a11y, dark mode, slow network |
| Slop | meter | meter + judgment | same | + PR body and commit messages |
| Verify | re-read your findings | skeptic pass | skeptic + rerun every repro | skeptic per seat + an independent rerun |

Details and how to pick "tests for touched code": `references/effort.md`.

### 3. Recon (before any judgment)

1. `detect`, with `--pr` when there is one. Use config `commands.*` over detected ones; if a detected command fails for setup reasons, ask the user once, then propose saving it to `.gauntlet.toml`.
2. Read the PR body, the linked issue, and the commit messages. Write down the intent in one sentence.
3. Read the repo's rules **from the base branch** (`guidelines.files` in config, plus any CLAUDE.md or AGENTS.md in touched directories). Cite rules with a permalink pinned to the base SHA.
4. Read the diff, then the code it touches: callers of every changed function, what it calls, its tests. A change can break code it doesn't touch.
5. List the contracts the change touches: API shapes, statuses, events, schemas, config keys, CLI flags, generated files. Anything a consumer outside the diff reads counts.
6. List the bots and humans already on the PR, and their unresolved threads.

Write a short **change map** in scratch: facts only (intent, files and functions touched, contracts, commands, worktree paths). No risky spots or hunches: seats find the risk themselves, so they aren't anchored on yours.

Shared `head` and `base` worktrees are read-only for everyone. A stage that writes files (the breaker's tests and mutations, coverage output, a UX build) gets its own pair: `worktrees ... --seat breaker`. When running Python anywhere, set `PYTHONDONTWRITEBYTECODE=1`.

### 4. Run the stages

Start the gates in the background first, then run the other stages while they finish. For each stage, the mode comes from what the user said, else config `agents.<stage>`: `solo`, `multi`, `auto` (multi when you can spawn subagents and either effort is deep or full, or the diff has 400+ added lines, which `detect` reports as `added_lines`; otherwise solo), or `off`. See `references/agents.md`.

- **A. Approach.** Is this the right change at the right layer, or a symptom fix? Is there a simpler path? Is there scope creep or a contract change buried in a feature PR? Brief: `prompts/approach.md`. Lenses: `references/principles.md`.
- **B. Gates.** Use `gate` for each command the effort level calls for, head vs base. Report counts and the env for both. A mismatch with the PR body's claims is a finding. Run coverage with its output written to scratch (e.g. `COVERAGE_FILE=<scratch>/.coverage`), then `diffcov`.
- **C. Review seats.** Seats: `prompts/reviewer.md` (correctness, risk, scale), `prompts/lean.md` (code that should not exist), `prompts/guidelines.md` (repo rules and contracts). Also run any external reviewer CLI that `detect` found and config allows (`references/agents.md`), and triage the bots' threads: confirmed, refuted, or already fixed. Don't re-raise what a bot already said; list it as still open.
- **D. Break it.** Write tests that try to fail the change, run them at head (and at base when classifying a failure), and mutate every guard or fix the change adds. Brief: `prompts/breaker.md`. Method: `references/breaking.md`.
- **E. UI/UX.** Run this when `detect` shows frontend changes, or a backend change that alters what the UI receives; otherwise mark it "no UI changes". Drive a real browser. Brief: `prompts/ux.md`. Procedure and checklist: `references/frontend.md`.
- **F. Slop.** Run `slop`, then judge what the meter can't see. Check every claim in the PR body against the diff. See `references/slop.md`.
- **G. Verify.** Every candidate finding faces the skeptic (`prompts/skeptic.md`), which tries to refute it. Re-read each cited line yourself and rerun the key repro. Keep only what survives. See `references/verification.md`.

### 5. Deliver

Format and posting rules: `references/delivery.md`. In short:

- A verdict in plain words (ship, fix first, or rethink) with 1-3 reasons.
- Numbered findings (must fix, should fix, follow-up), each with: where, the case, why it matters, the smallest fix, and evidence (PROVEN by a repro, test or mutation, or JUDGEMENT).
- Gates at head vs base, diff coverage, breaking tests (with the patch path), UI evidence, slop band, bot threads, what was not checked, and which seats and tools actually ran.
- Others' PRs: optionally a **pending** review, after a yes. The user's own work: offer to fix.

End with one line asking which findings the user is dropping and why.

### 6. Learn and clean up

- Record the run: `learn record` with repo, target, effort, modes, seats, bots, and findings (id, seat, severity).
- When the user drops or corrects a finding, record it with `learn outcome`. When they state a rule ("never flag X", "always run Y here"), save it with `learn add` (repo scope when it is about this repo).
- Save breaking tests as a patch in scratch, stop any servers you started, then run `worktrees --clean`.
