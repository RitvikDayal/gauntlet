# Learning

Gauntlet gets better at reviewing for a given person and repo by remembering three things: what they corrected (lessons), what each review did (runs), and which findings they took or dropped (outcomes).

## Where it lives

| File | Scope | Shared? |
|---|---|---|
| `~/.config/gauntlet/lessons.md` (or `$GAUNTLET_HOME`) | the user, every repo | no |
| `<repo>/.gauntlet/lessons.md` | this repo | yes, if the team commits it |
| `~/.config/gauntlet/runs.jsonl` | runs and outcomes, append-only | no |
| `~/.config/gauntlet/config.toml`, `<repo>/.gauntlet.toml` | settings | the repo file, if committed |

All of it stays on the machine. Nothing is uploaded.

## Lessons

**When to add one:** the user corrects the review or states a rule.

- "That's not a bug: the API guarantees sorted input." Record the outcome, and add a lesson if the reason generalizes.
- "Never post nits on Sam's PRs." Add a lesson (user scope).
- "In this repo, integration tests need `make db-up` first." Add a lesson (repo scope), and propose `commands.integration` in `.gauntlet.toml`.
- "Always run the browser pass on checkout changes." Add a lesson (repo scope).

```bash
gauntlet learn add "integration tests need make db-up first" --scope repo --tag commands --repo R
```

Write lessons as one plain rule, with the reason when there is one. Tag them by topic (`tests`, `posting`, `ui`, `commands`, `style`, `seats`) so related lessons can be merged later.

**When to read them:** step 0 of every review. They override SKILL.md and the references. If two lessons conflict, the newer one wins and you mention the conflict.

## Runs and outcomes

At the end of every review, record the run:

```bash
echo '{"repo":"shop","target":"PR 42","effort":"standard","modes":{"review":"multi"},
       "seats":["reviewer","lean","skeptic"],"bots":["coderabbitai[bot]"],
       "findings":[{"id":"1","seat":"reviewer","severity":"must"}]}' | gauntlet learn record
```

When the user says which findings they're dropping or taking, record each one:

```bash
gauntlet learn outcome --run <id> --finding 3 --verdict dismissed --reason "covered by e2e"
```

## Suggestions

`gauntlet learn suggest` reads the history and proposes changes, each with its evidence:

| Kind | Fires when | Proposes |
|---|---|---|
| effort-default | one level used in at least 70% of the last 10 reviews (minimum 3) | pre-select it, or pin it |
| seat-precision | a seat's findings accepted under 30% of the time (minimum 5 decided) | retune its brief or turn it off |
| defer-bot | a bot present on 3 of the last 5 reviews and not deferred | add it to `bots.defer` |
| promote-lessons | 3 or more lessons share a tag | merge them into one rule, in config or the repo's guidelines |

Show suggestions at step 0 in one short list. Apply one only after the user says yes: edit the TOML or the lessons file, then say what changed.

## Workflow learning

Watch for repeated manual steps and offer to make them default:

- the user always picks the same effort;
- the same command override every time;
- always skipping a stage;
- always asking for a pending review on others' PRs.

Offer each one once, as a config change.
