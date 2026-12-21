# Gauntlet

An adversarial code review skill for AI coding agents. Gauntlet tries to break a change before it merges: it runs the tests on both sides of the diff, attacks the edges, mutates the guards and opens the screens.

- **Asks how hard to try.** Quick, standard, deep or full. Full means every frontend and backend suite, integration, e2e, a browser pass at every viewport, and a review loop until nothing new turns up.
- **Runs tests at head and at the merge-base,** so only the failures the change introduced count against it.
- **Writes breaking tests** aimed at the riskiest logic, and **mutates every guard** the change adds to prove a test would notice.
- **Measures diff coverage** from lcov, Cobertura, coverage.py, Istanbul or Go reports.
- **Opens the UI in a real browser** for frontend changes: head vs base, keyboard only, states, accessibility, responsive layout, and a bad-UX checklist.
- **Uses independent reviewer agents, or one agent, per stage.** Seats never see each other's conclusions, and a skeptic seat tries to refute every finding before you see it.
- **Meters slop** on the added lines and in the PR description, and checks the description's claims against the diff.
- **Works with the reviewers already there.** It triages CodeRabbit, Copilot and other bot threads instead of repeating them, and can run Codex or other reviewer CLIs as extra seats.
- **Learns.** Your corrections become lessons that override the defaults. Past runs drive suggestions (default effort, seats you keep dismissing, bots to defer to) that apply only when you say yes.
- **Posts nothing without you.** The default output is a local report. For other people's PRs it can leave a *pending* review that only you can see and submit.

**Status (0.1.0):** tested end to end on the bundled Python fixture, in solo and multi-agent mode. The browser pass, pending PR reviews and external reviewer CLIs haven't had a live eval yet. Reports from real use are welcome.

```mermaid
flowchart LR
    A[Load lessons and config] --> B[Pin target]
    B --> C[Ask effort]
    C --> D[Recon: worktrees, detect, rules from base]
    D --> E[Gates head vs base]
    D --> F[Approach seat]
    D --> G[Review seats and external CLIs]
    D --> H[Breaker: tests and mutations]
    D --> I[UI/UX in a browser]
    D --> J[Slop meter]
    E --> K[Skeptic verifies every finding]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L[Report or pending review]
    L --> M[Record run and lessons]
```

## Install

**Claude Code (plugin):**

```bash
/plugin marketplace add RitvikDayal/gauntlet
/plugin install gauntlet@gauntlet
```

**Claude Code (manual):** copy `skills/gauntlet` to `~/.claude/skills/gauntlet` (for you) or `.claude/skills/gauntlet` (for one repo).

**Other agents:** `skills/gauntlet` is a standard Agent Skills folder (a `SKILL.md` with references and scripts). Put it wherever your agent loads skills from.

Requirements: Python 3.11+ and git. The GitHub CLI (`gh`) is optional; it's needed for PR metadata, bot detection and pending reviews.

## Use

```text
/gauntlet review PR 482
review my branch, try to break it
re-review PR 482 after the push
review the uncommitted changes, quick
```

Gauntlet asks for the effort level, unless you said it or pinned it in config:

| Stage | quick | standard | deep | full |
|---|---|---|---|---|
| Gates | tests for touched code | full unit suite, build, typecheck, lint | + integration | + every suite, frontend and backend, e2e |
| Coverage | | diff coverage | diff coverage | + files missing from the report |
| Review | one pass | correctness and lean seats | + guidelines and contracts, reviewer CLIs | + a seat per area, loop until clean |
| Break | | up to 5 breaking tests | + mutation on every new guard | + sweeps, failure injection, concurrency, load smoke |
| UI/UX | | open changed screens | full browser pass, head vs base | + all viewports, keyboard, a11y, dark mode |
| Verify | re-read | skeptic | skeptic + rerun repros | skeptic per seat + independent rerun |

## Configure

Copy [`gauntlet.example.toml`](gauntlet.example.toml) to `<repo>/.gauntlet.toml` (team settings) or `~/.config/gauntlet/config.toml` (your settings). Repo settings beat user settings, which beat the defaults. The main options:

- `review.effort`: `ask`, or pin a level.
- `agents.<stage>`: `solo`, `multi`, `auto` or `off`, for each of approach, review, break, ux, slop and verify. `auto` goes multi at deep or full effort, or on diffs of 400+ changed lines. On the eval fixture (a 37-line diff) both modes caught all 8 planted defects; multi cost about 5x the tokens and added corroboration, not coverage.
- `agents.external`: which reviewer CLIs may run.
- `bots.defer`: bots whose area Gauntlet leaves to them.
- `commands.*`: overrides for test, integration, e2e, coverage and dev-server commands when detection guesses wrong.
- `review.post`: `local`, or `pending-review` for other people's PRs.

## The harness

The skill's judgment is prose. The parts that must be exact are a stdlib Python CLI with no dependencies, where every subcommand prints JSON:

```bash
G=skills/gauntlet/scripts/gauntlet.py   # then: python3 $G <command>
python3 $G detect --repo . --base origin/main              # test, coverage, e2e, dev commands; frontend; CI; bots
python3 $G worktrees --repo . --base origin/main --pr 482 --into /tmp/g482
python3 $G gate --cmd "npm test" --head-dir /tmp/g482/head --base-dir /tmp/g482/base
python3 $G diffcov --repo . --base origin/main --head HEAD --report coverage/lcov.info
python3 $G mutate --file src/cart.py --line 42 --op negate --cmd "pytest tests/test_cart.py" --cwd .
python3 $G anchor --repo . --base origin/main --head HEAD src/cart.py:42
python3 $G slop --repo . --base origin/main --head HEAD --prose pr_body.md
python3 $G learn suggest --repo . --repo-name shop
```

## Learning

| File | What it holds |
|---|---|
| `~/.config/gauntlet/lessons.md` | your rules, for every repo |
| `<repo>/.gauntlet/lessons.md` | rules for one repo; commit it to share them with your team |
| `~/.config/gauntlet/runs.jsonl` | each review and which findings you took or dropped |

Tell Gauntlet "that's not a bug because…" or "always run the browser pass here", and it saves a lesson. After a few reviews, `learn suggest` proposes defaults from what you actually do. Everything stays on your machine.

## Tests and evals

```bash
python3 -m pip install pytest                  # one harness test drives a real pytest run
python3 -m unittest discover -s tests          # harness tests
python3 evals/run.py setup evals/fixtures/py-cart /tmp/cart-eval
# ...run the skill on /tmp/cart-eval (branch pr vs main), save its report...
python3 evals/run.py score evals/fixtures/py-cart report.md
```

The eval fixture is a small PR with planted defects: a boundary bug, a mutable default, a swallowed error, a float-money return type change, a weakened guard, a weak test and a slop-laden description. The scorer reports which defects the review caught. [`sample-report.md`](evals/fixtures/py-cart/sample-report.md) is a real report from a solo run at standard effort, which caught all 8.

## Layout

```text
skills/gauntlet/
  SKILL.md            the procedure
  references/         principles, effort, agents, breaking, frontend, slop, verification, delivery, learning
  prompts/            briefs for each independent seat
  scripts/            the harness
tests/                harness tests
evals/                seeded-defect fixtures and a scorer
```

## Credits

Gauntlet distills ideas from [superpowers](https://github.com/obra/superpowers), [ponytail](https://github.com/DietrichGebert/ponytail) and [de-slop](https://github.com/isatimur/de-slop), all MIT. See [CREDITS.md](CREDITS.md).

## License

MIT
