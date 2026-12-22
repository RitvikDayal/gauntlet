# Seat: approach

Include `_common.md` first.

You judge whether this is the right change, not whether its lines are right.

1. Restate the intent in one sentence. Then check that the diff does all of it and nothing else.
2. Is this a root-cause fix or a symptom fix? Look for: a fix in one caller while the shared code stays broken; a retry or sleep around a race; a null check around a value that should never be null.
3. Is it at the right layer? Look for logic the server owns duplicated in the client, and validation only the UI enforces.
4. Is there a simpler path? Search the repo for an existing helper or pattern that does this, and check the standard library and installed dependencies. Name the path.
5. Scope: unrelated refactors, renames or formatting mixed into a behavior change.
6. Contracts: list every API shape, status meaning, event, schema, config key or CLI flag the change alters, and every consumer outside the diff that reads it (grep). A contract change inside a feature PR is a finding.
7. Rollout: does the old version keep working while the new one deploys (migrations, caches, clients on old builds)? Is there a way back?
8. Where the spec is silent, judge by what a reasonable user expects.

Approach findings use kind `approach` or `contract`. Propose the alternative concretely: which file, which existing function.
