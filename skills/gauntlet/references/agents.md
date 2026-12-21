# Agents: solo, multi, external, bots

## Modes per stage

Config `agents.<stage>` sets the mode for approach, review, break, ux, slop and verify.

| Mode | Meaning |
|---|---|
| `solo` | You run the stage yourself, then attack your own result (below). |
| `multi` | Fresh subagents ("seats") run the stage independently and in parallel. |
| `auto` | `multi` when you can spawn subagents and either effort is deep or full, or the diff has 400+ changed lines; otherwise `solo`. |
| `off` | Skip the stage and list it under "not checked". |

`agents.max_seats` caps the finder seats running at once (approach, reviewer, lean, guidelines, breaker, ux). The skeptic runs after them and doesn't count. If you cannot spawn subagents, every stage runs solo; say so in the report.

## Why independent seats, and what they cost

A reviewer handed your hypothesis tends to return it confirmed. Seats get the change map (facts only), the worktree paths and the rules files, never your suspicions or other seats' output. They meet only at verify, where the skeptic sees every finding and you rule.

Seats are not free. On the bundled eval (a 37-line diff with 8 planted defects), solo and multi both caught all 8. Multi used about five times the tokens, and every real bug was found by two or more seats: it added corroboration, not coverage. That is why `auto` stays solo on small diffs at standard effort. Expect multi to pay off on large or cross-cutting diffs, where one context can't hold every caller. Report each seat's findings count and runtime (and tokens, when your tool shows them) so the user can judge.

## Running multi mode

1. **Worktrees.** The shared `head` and `base` are read-only for every seat. Make a private pair for each seat that writes: `worktrees ... --seat breaker` (and `--seat ux` when it builds or serves). Fill that seat's `{HEAD_DIR}` and `{BASE_DIR}` with its own pair.
2. **Briefs.** Fill `prompts/_common.md` once and save it to scratch as `brief-common.md`. Each seat's prompt is: "Read `<scratch>/brief-common.md` first; it is part 1 of your brief." Follow that with the seat's own prompt, its placeholders filled. Don't paste the common part into every seat.
3. **Launch** the finder seats in one message, so they run in parallel, up to `max_seats`.
4. **Collect verbatim.** Concatenate each seat's findings block, unedited, into `<scratch>/findings.md` under a `## <seat>` heading per seat. Don't paraphrase or merge yet: the skeptic must judge what the seats said.
5. **Skeptic.** Pass `<scratch>/findings.md` as `{FINDINGS}`. When it returns, compare its `received` id list with the ids in the file. Rule on any id it skipped yourself, or send it back.
6. **Merge.** For each `duplicate-of` ruling, keep the finding with the strongest evidence. Carry over a better case or fix from the duplicate, and credit every seat that found it (`seats` list in `learn record`).

## Seat catalogue

| Seat | Brief | Hunts |
|---|---|---|
| approach | `prompts/approach.md` | wrong change, wrong layer, symptom fix, scope creep, buried contract change |
| reviewer | `prompts/reviewer.md` | bugs, risk, scale, broken callers |
| lean | `prompts/lean.md` | code to delete, reuse, merge, or never write |
| guidelines | `prompts/guidelines.md` | repo rule breaks, contract changes and their consumers |
| breaker | `prompts/breaker.md` | writes tests and mutations that make the change fail |
| ux | `prompts/ux.md` | broken or bad UI and UX in a real browser |
| skeptic | `prompts/skeptic.md` | refutes every candidate finding |

Fill each brief's `{placeholders}` from the change map. At full effort, split `reviewer` into one seat per touched area. Every brief starts with `prompts/_common.md` (see "Running multi mode").

## Solo protocol: two hats

When a stage runs solo, do it in two passes:

1. **Finder.** Run the stage as its seat would.
   Use the seat briefs in `prompts/` as checklists for what to hunt, and write your findings in the shape from `prompts/_common.md` in your scratch notes, so the verify step has one list to work from.
2. **Prosecutor.** This is the skeptic seat done by you: run `prompts/skeptic.md`'s checks over your list. For each finding, write the strongest argument that it is wrong (the input can't occur, a caller already guards it, a test already covers it), then check that argument in the code. Keep the finding only if the argument fails. For each area where you found nothing, name the input most likely to break it and check that one input.

## External reviewer CLIs

`detect` lists the installed ones. Config `agents.external` says which you may use. Run each from the head worktree, in the background, with stdin closed, and treat its output as one more seat: verify every item, and never cite the tool's name as the authority.

| CLI | Typical call |
|---|---|
| Codex | `git branch -f gauntlet-base <merge-base> && codex exec review --base gauntlet-base < /dev/null > codex.out 2>&1` (`--base` takes no prompt; delete the branch afterwards) |
| CodeRabbit | `coderabbit review --plain --base <base>` |
| Gemini, Cursor | a non-interactive prompt with the diff range and `prompts/reviewer.md` |

If a CLI fails (auth, credits, version), read the error, say in the report that it did not run and why, and move on. Never call a pass by your own agents by an external tool's name.

## Bots already on the PR

`detect --pr` lists bot reviewers (CodeRabbit, Copilot, Claude, Greptile, Sourcery, SonarCloud, Codecov, code scanning and others) and the checks.

1. Read their unresolved threads (`gh api graphql` `reviewThreads`, or the PR comments).
2. Mark each one confirmed, refuted, or already fixed, against the head code. If the author declined one with reasons, weigh the reasons.
3. Do not re-raise a confirmed bot finding as your own; list it under "still open from other reviewers".
4. Note bots that skipped: some only review PRs against the default branch, and a rate-limited pass is not a review.
5. Bots in config `bots.defer` own their area (e.g. a security scanner). Still triage their threads, but don't duplicate their scan.

## Learned tuning

`learn suggest` reports seats whose findings users keep dismissing, and bots that keep appearing. Surface those to the user; change config only on a yes.
