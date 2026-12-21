# Changelog

## 0.1.0

First release.

- `SKILL.md` procedure: four effort levels, a solo or multi-agent mode for each stage, approach and review seats, a breaker, a UI/UX browser pass, a slop meter, a skeptic verify pass, local reports or pending PR reviews, and a learning loop.
- Stdlib Python harness with `detect`, `worktrees` (with per-seat checkouts), `gate` (head vs merge-base; parses pytest, unittest, jest, vitest, go, cargo, rspec and maven output), `diffcov` (lcov, Cobertura, coverage.py, Istanbul, Go), `mutate` (negate, boundary, replace, delete; invalid mutations are reported as invalid), `anchor`, `slop`, `learn` and `config`.
- Seeded-defect eval (`evals/fixtures/py-cart`) with a scorer. Solo and multi-agent runs at standard effort both caught all 8 planted defects. Multi-agent mode cost about five times the tokens.
