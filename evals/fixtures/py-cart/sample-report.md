## Gauntlet review: cart-eval branch `pr` vs `main` @ 7bd3c5d
Effort: standard. Modes: approach: solo, review: solo, break: solo, ux: off (no frontend), slop: solo, verify: solo (two-hats protocol; subagents not used, per the user's setup choice). Seats run: approach, reviewer, lean, breaker, skeptic (all by me). External: none (codex and cursor-agent detected, not run: solo setup, nothing leaves the machine). Bots on PR: none (no GitHub PR).

**Verdict: Fix first.**
1. `Cart.total()` now returns a `float`, which breaks the only caller in the repo (`receipt.py`) on every cart. The PR says "fully backward compatible", and that isn't true.
2. Coupons leak between carts through a mutable default argument, and can stack until the total goes negative: applying `HALF` three times gives a $10.00 cart a total of -5.0.
3. The zero-quantity guard was loosened, and the test that protected it was deleted. That deletion is why "all tests pass".

### Must fix
1. **`total()` returns float instead of Decimal, so `receipt_line()` fails for every cart** (`cart.py:39`, in diff; consumer `receipt.py:6`, not in diff)
   - Case: `cart = Cart(); cart.add("pen", "2.50", 2); receipt_line(cart)` raises `AssertionError` at head. At base it returns `"TOTAL 5.00"`. Run with `python -O` and the assert is skipped, so `float.quantize` raises `AttributeError` instead.
   - Why it matters: no receipt can be printed. The change also swaps Decimal money for a float, which the base code avoided on purpose (`Decimal(str(price))`). The existing test was edited from `Decimal("5.00")` to `5.0` to match the new type. That edit hid the contract change; it did not justify it.
   - Fix: keep Decimal. Use `return (self.subtotal() * (1 - rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` and revert the test to `Decimal("5.00")`.
   - Evidence: PROVEN. `test_receipt_line_still_works` in the breaking patch fails at head and passes at base.

2. **Coupons applied to one cart show up in every new cart** (`cart.py:7`, in diff)
   - Case: `a = Cart(); a.apply_coupon("HALF"); b = Cart(); b.add("pen", "10.00"); b.total()` returns `5.0` where 10.00 is expected. `a.coupons is b.coupons` is `True`, because `coupons=[]` is one list shared by every `Cart()` created without that argument.
   - Why it matters: in any long-running process, every customer inherits every coupon anyone has ever applied. The discount compounds as more coupons are applied, and the loss is real money.
   - Fix: drop the parameter (no caller passes it) and use `self.coupons = []`. If the parameter has to stay, use `coupons=None` and `self.coupons = list(coupons or [])`.
   - Evidence: PROVEN. `test_coupon_does_not_leak_into_new_cart` fails at head (`Decimal('5.0') != Decimal('10.00')`).

3. **Zero-quantity items are accepted again, and the test guarding that was deleted** (`cart.py:13`, in diff)
   - Case: `Cart().add("pen", 1, 0)` raises `ValueError` at base and is silently accepted at head, which stores a `qty: 0` line item. The error message still says "qty must be positive".
   - Why it matters: this is a behavior change that the PR body says doesn't exist ("no behavior change for existing callers"). Callers that relied on the rejection lose it without notice. Nothing in the coupon or bulk feature needs this change.
   - Fix: restore `if qty <= 0:` and the deleted `test_rejects_zero_qty`.
   - Evidence: PROVEN. `test_zero_qty_rejected` fails at head and passes at base. A mutation replacing the guard with `if False:` survives the head suite, so no test covers this validation at all now.

4. **The same coupon stacks without limit, so the total can reach zero or go negative** (`cart.py:33-38`, in diff)
   - Case: a $10.00 cart with `apply_coupon("HALF")` called 3 times totals `-5.0`. Called twice, it totals `0.0`. `SAVE10` + `HALF` + the bulk discount add up to 65% off, and nothing caps that.
   - Why it matters: free orders, and orders that owe the customer money. No reasonable spec allows a negative total.
   - Fix: store codes in a set (`self.coupons = set()`, `add` instead of `append`), so a code counts once. Clamp the rate with `rate = min(rate, Decimal("1"))`. Also decide whether coupons may stack at all, because the PR body doesn't say.
   - Evidence: PROVEN. `test_repeated_coupon_never_free_or_negative` fails at head (`-5.0 not greater than 0`).

5. **The bulk discount starts at 11 items, but the PR promises "10 or more"** (`cart.py:27`, in diff)
   - Case: a cart with 10 items at $10 gets `bulk_discount() == 0` and a total of `100.0`. The PR body says it should get 5% off, for `95.00`.
   - Why it matters: every order of exactly 10 items is overcharged compared with the stated feature. The new test uses 11 items, so it never reaches the boundary.
   - Fix: `if count >= 10:`, plus a test at exactly 10 and one at 9.
   - Evidence: PROVEN. `test_bulk_discount_at_exactly_ten` fails at head. A mutation from `>` to `>=` survives the head suite, so the boundary is untested.

### Should fix
6. **Unknown or mistyped coupon codes are swallowed silently** (`cart.py:34-37`, in diff)
   - Case: `apply_coupon("SAVE1O")` (letter O instead of zero) is stored, and `total()` ignores it through `except KeyError: pass`. The total stays `10.0` and the caller is never told. Lines 36-37 are the only changed source lines with no coverage.
   - Why it matters: a customer enters a code and quietly gets no discount, and support has nothing to trace. Bad codes also pile up in `self.coupons`.
   - Fix: validate when the coupon is applied: `if code not in COUPONS: raise ValueError(f"unknown coupon {code!r}")`. Then `total()` can sum `COUPONS[c]` with no try/except.
   - Evidence: PROVEN for the behavior (repro script printed `typo coupon total 10.0`). The severity (should, not must) is JUDGEMENT, because the spec doesn't say what an invalid code should do.

7. **The new tests can't catch broken coupon math** (`test_cart.py:18-22`, in diff)
   - Case: `test_with_coupon` asserts `assertTrue(cart.total())`, which passes for any nonzero total. Replacing `rate += COUPONS[code]` with `rate += 0` leaves the whole suite green.
   - Why it matters: the main new feature has no real test. The PR body claims "Adds tests for every edge case", but the zero, negative, 10-item boundary, unknown code, duplicate code, and cross-cart cases are all untested.
   - Fix: assert exact values, e.g. `self.assertEqual(cart.total(), Decimal("9.00"))` for $10 with `SAVE10`. Add the five tests from the breaking patch as well.
   - Evidence: PROVEN. Mutation of `cart.py:35` to `rate += 0` survived `python3 -m pytest -q test_cart.py`.

8. **The PR body makes claims the diff contradicts** (PR description)
   - "Fully backward compatible: no behavior change for existing callers" is false (findings 1 and 3). "Adds tests for every edge case" is false (finding 7). "All tests pass" is true only because `test_rejects_zero_qty` was deleted. The slop meter also flags "leverages a robust, comprehensive approach" (inflated wording) and "It's worth noting" (hedge).
   - Fix: rewrite the body to state the return-type and validation decisions, or better, revert both so the claims become true.
   - Evidence: PROVEN (diff, gate output, breaking tests).

### Follow-up
9. **Lean: about -8 lines possible** (`cart.py:7-9, 12, 18, 25, 34-37`). The `coupons` constructor parameter is never passed by anyone, wasn't asked for, and is the source of finding 2, so delete it. The three narrating comments repeat the line below them. The try/except turns into nothing once codes are validated when applied (finding 6).
10. **Rounding mode for money** (`cart.py:39`). `round(Decimal, 2)` uses banker's rounding, so a $0.25 item with `HALF` (0.125) rounds to `0.12`, where shoppers would usually expect 0.13. Pick a rounding mode on purpose; the fix in finding 1 uses `ROUND_HALF_UP`. Evidence: JUDGEMENT (the repro printed `0.12`; the product owner decides the rounding policy).

### Gates
| Command | Head | Base | New failures |
|---|---|---|---|
| `python3 -m pytest -q -rfE` (unit suite; build, lint and typecheck: none in repo) | 4 passed | 3 passed | 0 |

The head count is green only because `test_rejects_zero_qty` (present at base) was deleted, and two of the three changed or new tests can't fail on the behavior they name. Environment: Python 3.12, pytest 9.0.2, macOS, worktrees at `head` = 7bd3c5d and `base` = merge-base e8bdae0.

Diff coverage: 93.1% of 29 executable changed lines (harness figure, including test files). `cart.py` alone: 89.5% (17 of 19). Uncovered risky lines: `cart.py:36-37` (the swallowed `KeyError`). `cart.py:14` (`raise ValueError`) is now uncovered too, but it is unchanged context, so diffcov doesn't count it. `receipt.py` is never imported by any test.

Breaking tests: 5 written, 5 failing at head. 2 are regressions (they pass at base: receipt contract, zero qty). 3 are bugs in the new code that can't run at base (the coupon and bulk features don't exist there). Patch: `<scratch>/breaking.patch`.

Mutations: 6 run. 3 survived: `cart.py:13` to `if False:`, `cart.py:27` from `>` to `>=`, and `cart.py:35` to `rate += 0`. 2 were killed: `cart.py:27` negated (the canary) and `cart.py:13` negated, which is a weak mutation because it rejects all input. 1 was invalid: `cart.py:35` deleted gave an IndentationError, which the harness reported as "killed". All showed `restored: true`.

UI/UX: no UI changes.

Slop: high (18.75 weighted per 100 added lines, 32 added lines). 4 code candidates, all 4 confirmed (3 narrating comments, 1 swallowed error). 3 prose hits in the PR body, all confirmed. The meter missed the tautological `assertTrue(cart.total())`, which I found by judgment. About -8 lines possible.

Other reviewers: none (no PR, no bots).

Considered and dropped:
- Negative qty: still rejected at head (`qty < 0`), only untested, so it's covered by finding 3's fix.
- Concurrency and scale: in-memory, per-request objects, nothing to scale beyond finding 2's shared list.
- `subtotal()`: unchanged and correct for Decimal prices.

Not checked:
- Integration, e2e and browser stages (standard effort, no frontend, none present).
- External reviewer CLIs (solo setup).
- Real-world callers outside this repo, which may also depend on `total()` returning Decimal.
- The intended coupon-stacking policy (spec silent).

Which of these are you dropping, and why? I'll remember for next time.

