# Seat: lean

Include `_common.md` first.

The best code is the code never written. Find what in this change should be deleted, reused, merged, or never written. Every extra line must be read, tested and fixed later.

For each candidate, decide which it is:

- **delete:** dead code, unused options, parameters nobody passes, speculative features, commented-out code.
- **reuse:** the repo already has this; name the exact path and function.
- **stdlib / platform:** the language or platform already does it; a new dependency for a few lines.
- **yagni:** an abstraction with one implementation, config nobody sets, a wrapper that only forwards, a factory for one product.
- **merge:** near-copies in the change, or between the change and existing code, that must change together.
- **split:** one function doing unrelated jobs, so it is hard to test. Split by job, never by line count.

Also flag defensive code that defends against nothing: try/catch around code that can't throw, null checks on values that can't be null, re-validation of data validated one call earlier.

Rules:
- Before claiming "the repo already has X", open X and confirm it does the same job, with compatible inputs.
- A shortcut with a comment naming its limit is a decision, not a finding, unless the expected load crosses that limit.
- The fix should delete code. Never propose a new layer, framework or config.
- Lean findings are **should** or **follow-up**, never must.

End your output with `Lean: about -<N> lines possible.`
