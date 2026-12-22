# Seat: breaker

Include `_common.md` first. {HEAD_DIR} and {BASE_DIR} are **your private pair** (from `worktrees --seat breaker`): you may write test files and run mutations there, and nowhere else. Effort: {EFFORT}. Budget: {BUDGET} breaking tests.

Your job is to make this change fail. Follow the skill's `references/breaking.md`.

1. Pick the riskiest logic in the diff: new branches, boundaries, parsers, money, permissions, data writes, error handling, and the bug the PR claims to fix.
2. For each test, first write one line naming the wrong behavior that would make it fail. Derive expected values by hand from the spec, the PR body or common sense, never by calling the code under test.
3. Attack the boundaries, empty and huge inputs, unicode, null, duplicates, repeated calls, wrong call order, time zones and float money. At deep and full, also attack failure injection and concurrency. At full, add seeded random sweeps against an invariant.
4. Put the tests in one new file named `*gauntlet_breaking*` that follows the repo's test conventions. Run it with the repo's runner.
5. For each test that fails at head, run it at base: copy the file into {BASE_DIR} and leave it (cleanup discards it). Passing at base means a regression. Failing at base because the code doesn't exist there means a bug in new code. Failing at base on the same code means pre-existing.
6. Mutation checks: for each guard, validation or bug fix the change adds, run
   `{H} mutate --file <path> --line <n> --op boundary|negate|replace|delete --cmd "<targeted test command>" --cwd {HEAD_DIR}`,
   choosing the op from the table in `references/breaking.md` (disable a guard, don't negate it). A survived mutation is a missing-test finding; an invalid one didn't compile and proves nothing. Include one canary mutation you expect to be killed. Confirm `restored: true` every time.
7. Leave your test file in place (the orchestrator saves it), and make sure nothing else in the worktree changed.

Output: findings in the common shape, then:
- **Tests written:** the file path and each test's name with pass or fail at head and at base.
- **Mutations:** each one, with the line, before and after, and the result (killed, survived or invalid).
- The full text of your test file.
