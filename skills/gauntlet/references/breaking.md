# Breaking the change

Green tests prove only what they test. This stage tries to make the change fail on purpose.

## Breaking tests

1. **Pick targets.** The riskiest logic in the diff: new branches, boundaries, parsers, money, permissions, data writes, error handling, and the bug the PR claims to fix.
2. **Name the break first.** Before writing a test body, write one line saying which wrong behavior would make it fail. If you can't name one, don't write the test.
3. **Derive expectations independently.** Use literals and hand-checked values from the spec, PR body or common sense, never values computed by the code under test.
4. **Attack inputs:**
   - boundaries: 0, 1, -1, exactly at a threshold, one past it;
   - empty, very large, unicode, whitespace, duplicates, unsorted input;
   - null, undefined, NaN;
   - time zone and DST edges;
   - float money;
   - repeated calls (idempotency), and calls in the wrong order.
5. **Attack the environment (deep, full):** the dependency throws, times out or returns partial data; two calls run at once; a retry after a partial write.
6. **Sweeps (full):** a seeded random loop over the input space, comparing against a simple reference model or an invariant (total never negative, output sorted, round trip equals input). Print the seed on failure.
7. **Write them where the repo's tests live**, in the breaker's private head worktree (`worktrees --seat breaker`) when other stages share the head, in a new file named `*gauntlet_breaking*` that follows the repo's test conventions and runner. Run only that file first.
8. **Classify each result:**
   - Fails at head: run it at base too.
     - Passes at base: a **regression** (must fix).
     - Fails at base because the code under test doesn't exist there (new function, new feature): a **bug in new code**, judged on its own severity.
     - Fails at base on the same code: a **pre-existing** bug (report it, marked pre-existing).
   - Passes: evidence the behavior holds. Offer it to the user as a test worth keeping.
   - Errors (import, setup): fix the test, not the code. A test that never ran proves nothing.
   To run a test at base, copy the file into the base worktree and leave it there: `worktrees --clean` discards it and lists what it discarded.
9. **Save** the file as a patch in scratch (`git -C <head> diff --no-index /dev/null <file> > breaking.patch || true`, since `diff --no-index` exits 1 when there is a difference; or just copy the file) before cleaning up the worktrees.

## Mutation checks

For each guard, validation, condition or bug fix the change adds, pick the mutation that a missing test would let through:

| Line | Mutation | Why |
|---|---|---|
| a comparison (`>=`, `<`) | `--op boundary` | off-by-one: `>=` to `>`, `<` to `<=` |
| a validation or guard (`if qty <= 0: raise`) | `--op replace --with "    if False:"` (keep the indent), or `boundary` | disables the guard; negating it would reject every input and is always killed, which proves nothing |
| a branch condition | `--op negate` | takes the other branch |
| a statement (an increment, a call, an assignment) | `--op replace` with a no-op that still compiles (`rate += 0`, `pass`) | removes the effect |
| a whole-line early return | `--op delete` | only if the result still compiles |

```bash
gauntlet mutate --file <head>/<path> --line <n> --op boundary --cmd "<targeted test command>" --cwd <head>
```

- `killed`: a test noticed. Good.
- `invalid`: the mutation didn't compile, so it says nothing about the tests. Pick a mutation that compiles.
- `did-not-run`: the test command wasn't found (exit 126 or 127). Fix the command; this is not evidence either way.
- `survived`: no test guards that line. That is a **missing-test** finding, PROVEN by the mutation. Quote the before and after.
- Use `--op delete` for a guard that is a whole line (`if not ok: return`), and `--op replace --with "<text>"` for a precise change such as `>=` to `>`.
- Check `restored: true` in every result. If it is false, stop and fix the file by hand before anything else.
- Make one mutation that you expect to be killed, as a canary. If even that survives, the test command isn't running the tests you think it is.

## Coverage

Run the coverage command (`commands.coverage` or the detected one), then `gauntlet diffcov --report <file>`. Python without pytest-cov: `python3 -m coverage run -m pytest && python3 -m coverage json -o coverage.json` (needs the `coverage` package). The headline percentage excludes test files.

- Uncovered changed lines that hold risky logic are missing-test findings. Uncovered logging or trivial forwarding lines are not.
- Changed source files missing from the report are either never imported by the tests or excluded by config. Find out which.
- Report the diff coverage percentage with the number of executable changed lines, never a bare percentage.

## Test quality in the diff

Flag new tests that cannot fail:

- mirror assertions;
- assertions only on mocks;
- `assert True`, truthy checks of values that are always truthy;
- snapshot-only tests of logic;
- tests marked skip.

Also flag change detectors that will fire on redesign and sleep through bugs. The `slop` meter flags some of these; confirm each one by reading it.
