# Slop

Slop is code or prose that costs readers more than it gives. Generated code makes a lot of it, and reviewers pay for it on every later read.

## The meter

```bash
gauntlet slop --repo R --base B --head H --prose pr_body.md
```

It counts candidates on **added lines only**. Each kind has a weight; the weighted count per 100 added lines gives a band:

| Band | Weighted per 100 added lines |
|---|---|
| low | under 2 |
| medium | 2 to 6 |
| high | over 6 |

Kinds it detects:

- narrating comments ("Check if the user exists" over `if user:`);
- banner comments;
- emoji;
- swallowed errors, on one line or split across two;
- placeholders (TODO, FIXME, NotImplementedError, "for now");
- debug leftovers;
- type and lint escape hatches;
- skipped tests, tautological tests, test files with no assertions;
- five-line blocks repeated within the change;
- comment-heavy files.

For prose it flags hedges, listicle stems, dead transitions, AI vocabulary, servile phrases, inflated claims, and the em-dash rate.

**The meter is a pointer, never a verdict and never a gate.** Confirm each candidate by reading it. A TODO with an owner and a ticket can be fine; `# noqa` with a reason can be right.

## Judgment pass (what the meter can't see)

- Comments that restate the next line, docstrings longer than the function, comments narrating history ("changed X to Y").
- Wrappers that only forward, an interface with one implementation, config nobody sets, a factory for one product.
- try/catch around code that cannot throw, null checks on values that can't be null, defensive copies of immutable data.
- Unrequested features, options and flags: name them.
- Needless type conversions and re-wrapping of values the platform already gives in the right form.
- Dead code the change adds: unused imports, exports nobody imports, parameters nobody passes.
- **PR body claims.** Check each claim against the diff and the gate output ("adds tests for every edge case", "no behavior change", "fully backward compatible"). A false claim is a finding.

## Report

One line, then the top confirmed items:

> Slop: medium (4.1 per 100 added lines). 9 candidates, 6 confirmed. About -40 lines possible.

Slop items are **should** or **follow-up** severity, never must, unless they hide a bug (a swallowed error that loses data is a bug).

Prose rules are adapted from de-slop (MIT, Timur Isachenko). For a full prose rewrite, use de-slop itself.
