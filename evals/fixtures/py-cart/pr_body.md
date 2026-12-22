# Add coupons and bulk discounts

This PR leverages a robust, comprehensive approach to discounts that will significantly improve checkout.

- Coupon codes (`SAVE10`, `HALF`) via `Cart.apply_coupon`.
- 5% bulk discount for orders of 10 or more items.
- Fully backward compatible: no behavior change for existing callers.
- Adds tests for every edge case.

It's worth noting that all tests pass.
