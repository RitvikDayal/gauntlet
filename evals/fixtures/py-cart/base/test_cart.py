import unittest
from decimal import Decimal

from cart import Cart


class CartTest(unittest.TestCase):
    def test_subtotal(self):
        cart = Cart()
        cart.add("pen", "1.10", 3)
        self.assertEqual(cart.subtotal(), Decimal("3.30"))

    def test_rejects_zero_qty(self):
        with self.assertRaises(ValueError):
            Cart().add("pen", 1, 0)

    def test_total_without_discounts(self):
        cart = Cart()
        cart.add("pen", "2.50", 2)
        self.assertEqual(cart.total(), Decimal("5.00"))


if __name__ == "__main__":
    unittest.main()
