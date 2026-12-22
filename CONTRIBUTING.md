# Contributing

## Ground rules

- **The harness stays stdlib-only** (Python 3.11+). It has to run anywhere an agent runs, with nothing to install.
- **Prose for judgment, scripts for facts.** Anything that must be exact (test results, coverage, line anchors, mutation results) belongs in `scripts/`, with a test. Judgment belongs in `SKILL.md`, `references/` or `prompts/`.
- **Keep SKILL.md short.** It is loaded on every review. Detail goes in a reference file that SKILL.md points to.

## Tests

```bash
python3 -m pip install pytest   # one gate test drives a real pytest run
python3 -m unittest discover -s tests -v
```

Every new harness behavior needs a test that fails without it. Check that it does by breaking the code on purpose: `skills/gauntlet/scripts/gauntlet.py mutate --file <file> --line <n> --op negate --cmd "python3 -m unittest discover -s tests" --cwd .` should report `killed`.

## Evals

A change to the skill's prose is tested by running the skill. Use the seeded-defect fixture:

```bash
python3 evals/run.py setup evals/fixtures/py-cart /tmp/cart-eval
# Run Gauntlet on /tmp/cart-eval (branch pr vs main) with your agent, and save the report.
python3 evals/run.py score evals/fixtures/py-cart report.md
```

Ask the agent to append a "Skill friction" section to its report; most fixes so far came from there. New fixtures are welcome, especially frontend ones and other languages. A fixture has `base/`, `pr/`, an optional `pr_body.md`, and an `expected.json` listing each planted defect with keywords a correct finding would use.

## Credits

If you adapt text or ideas from another project, add it to `CREDITS.md` with its license.
