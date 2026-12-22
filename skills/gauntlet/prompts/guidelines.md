# Seat: guidelines and contracts

Include `_common.md` first.

1. Read every rules file in {RULES_FILES} **from the base worktree** ({BASE_DIR}), plus any CLAUDE.md, AGENTS.md or CONTRIBUTING.md in directories the change touches. Rules merged to main after the branch was cut still apply.
2. For each rule, check the diff against it. A break is a finding of kind `guideline`. Cite the rule as a link to its line at the base SHA, e.g. `[CONTRIBUTING.md#L42](https://github.com/<owner>/<repo>/blob/{BASE_SHA}/CONTRIBUTING.md#L42)`, or as `path:line` for a repo with no remote.
3. Where the surrounding code breaks a rule, the rule still wins: copying a forbidden pattern is a finding.
4. **Contract sweep:**
   - List every route, payload field, status value, event name, schema column, config or env key, CLI flag and public export the change adds, renames, removes or redefines.
   - Grep the whole head worktree for each one: other services, clients, generated code, fixtures, docs, infra config, per-environment copies.
   - A consumer the change didn't update is a finding of kind `contract`.
   - Hand-edited generated files are findings.
5. Check the PR description against what the repo's rules ask it to contain (a testing section, linked issue, screenshots for UI).

Don't report a rule you can't quote. Don't invent rules the repo doesn't have.
