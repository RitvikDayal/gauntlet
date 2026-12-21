# Verification

Agents miscount, mis-cite and over-claim. Nothing goes in the report until it survives this.

## For every finding you keep

1. **Re-read the cited lines at the head commit** yourself. Check that the file and line exist, that the code says what the finding claims, and that the caller exists.
2. **Check the case.** Can that input or state actually reach this code? Trace one real path from an entry point.
3. **Prove what you can.** Run the failing test, the repro command or the mutation yourself, even when a seat already did. Mark it PROVEN only if you saw it fail.
4. **Check the fix, not only the diagnosis.** Would the proposed fix work, and does it break anything else? Note any fix you rejected, and why.
5. **Check the anchor.** For a posted review, run `gauntlet anchor` on every inline location. For a line outside the diff, anchor on the nearest changed line and name the real line in the text.

## The skeptic

At standard and above, the skeptic (`prompts/skeptic.md`) gets every candidate finding and tries to refute each one: the input can't occur, a guard upstream handles it, a test covers it, the spec allows it, or the fix is wrong. You rule on each refutation by reading the code. Dropped findings are listed in one line each under "considered and dropped", so the user can disagree.

## For the verdict

- Before you say "ship", name the input most likely to break the change and check it once more.
- Before you say "fix first", make sure at least one must-fix is PROVEN or clearly reasoned.
- Counts in the report come from command output (test counts, coverage, mutation results), with the environment named.
- The "not checked" list is honest: browser UI you couldn't open, suites you couldn't run, infra you didn't start, auth paths you couldn't reach.

## Removing or narrowing a guard

When the change removes or narrows a guard, name the property it protected, find every caller that relied on it, and ask what else used it as a signal. A narrower protection must be shown to fire on realistic input.
