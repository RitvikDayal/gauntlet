# Credits

Gauntlet distills ideas from these projects. Thank you to their authors.

| Project | License | What Gauntlet takes from it |
|---|---|---|
| [superpowers](https://github.com/obra/superpowers) by Jesse Vincent | MIT | The reviewer brief: a read-only reviewer, "the spec is a vision, not a list", the declined-to-judge list, and no reviewer spawning more reviewers. Verification before completion. From "writing good tests": name the break before writing the test, no mirror assertions, no change detectors. |
| [ponytail](https://github.com/DietrichGebert/ponytail) by Dietrich Gebert | MIT | The review order (correct, safe, holds under load, tested, fast, lean), the concrete-case rule ("no case, no finding"), the lean categories (delete, reuse, stdlib, yagni, merge, split), and plain-English findings. |
| [de-slop](https://github.com/isatimur/de-slop) by Timur Isachenko | MIT | A subset of the prose slop patterns in `scripts/slop.py` (hedges, listicle stems, dead transitions, servile phrases). |
| Claude Code `/code-review` by Anthropic | proprietary | Ideas only, no text: effort levels chosen by the user, and a separate verification pass before findings are reported. |

The per-stage procedure (head vs merge-base gates, one independent reviewer per change, mutation checks, anchor checks for inline comments, pending reviews that only the user submits, and a corrections log that overrides the skill) comes from a private review workflow by the original author, generalized here for any repository.
