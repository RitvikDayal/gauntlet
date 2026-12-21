# Delivery

## Terminal report (always)

```markdown
## Gauntlet review: <target> @ <short head sha>
Effort: <level>. Modes: <stage: mode, ...>. Seats run: <seat (findings, minutes, tokens if known), ...>. External: <CLIs that ran, or "none">. Bots on PR: <list>.

**Verdict: <Ship | Fix first | Rethink>.** <1-3 numbered reasons.>

### Must fix
1. **<One-line claim>** (`path:line`)
   - Case: <input or state> leads to <wrong result>.
   - Why it matters: <who or what breaks>.
   - Fix: <smallest change; a code snippet when exact>.
   - Evidence: PROVEN (<test, command or mutation>) | JUDGEMENT (<what would prove it>).

### Should fix
### Follow-up

### Gates
| Command | Head | Base | New failures |
|---|---|---|---|

Diff coverage: <pct> of <n> executable changed lines. Uncovered risky lines: <list>.
Breaking tests: <n> written, <n> failing at head (<n> regressions, <n> bugs in new code, <n> pre-existing). Patch: `<path>`.
Mutations: <n> killed, <n> survived, <n> invalid.
UI/UX: <screens checked, viewports, screenshot paths> or "no UI changes".
Slop: <band> (<weighted>/100 lines), <n> confirmed, about -<n> lines possible.
Other reviewers: <bot threads: confirmed / refuted / fixed / still open>.
Considered and dropped: <one line each>.
Not checked: <honest list>.

Which of these are you dropping, and why? I'll remember for next time.
```

Number findings across all groups so the user can say "fix 2 and 5". Use plain words; explain a technical term the first time. Skip empty sections.

## The user's own work

Deliver only the terminal report. Offer to fix the findings; if they accept, fix them in their working tree (not the scratch worktrees) one finding at a time, and rerun the relevant gates.

## Someone else's PR: pending review

Post only when config `review.post = "pending-review"` or the user asks, and only after the user says yes to posting. The review stays **pending**: only the user can see it until they submit it.

1. Re-check the head: `gh pr view N --json headRefOid`. If it moved, re-review the new commits first.
2. Build `review.json`:
   ```json
   {"commit_id": "<full head sha>", "body": "<summary>",
    "comments": [{"path": "src/cart.py", "line": 42, "side": "RIGHT", "body": "<comment>"}]}
   ```
   Leave out `event`; that is what keeps it pending. Use `start_line` and `start_side` for ranges. Every location must pass `gauntlet anchor`.
3. Comment body: a bold one-line claim, the concrete case, then the smallest fix. Use a `suggestion` block only when the fix is exact and compiles as written. Mark follow-ups as follow-ups. No nits unless config `review.nits_on_others` is true.
4. Summary body: the verdict and why in 1-4 numbered points; what was checked and holds (gate counts); what no test covers; other reviewers' threads still open.
5. Post: `gh api -X POST repos/<owner>/<repo>/pulls/N/reviews --input review.json`. Confirm with `gh api repos/<owner>/<repo>/pulls/N/reviews/<id>/comments`. Pending comments show `line: null`, which is normal.
6. To edit a pending draft, use GraphQL `updatePullRequestReviewComment` or `updatePullRequestReview` on the `node_id`; REST PATCH returns 404 on pending comments. Rewrite from the comment's **current** body, since the user may have edited it in the browser.
7. If the review is no longer PENDING, the user submitted it: never touch it again. New findings go in a new pending review.

Posted text never mentions the review tool, agents, models or this skill.

## Re-review

Give every earlier finding a status: **FIXED** (show where), **STILL** (still present, with the current line), or **CHANGED** (partly addressed, or a new problem introduced by the fix). Then give the findings in the new commits. Review old head to new head, not the whole PR again, unless the base moved.
