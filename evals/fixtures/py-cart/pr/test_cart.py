import unittest
from decimal import Decimal

from cart import Cart


class CartTest(unittest.TestCase):
    def test_subtotal(self):
        cart = Cart()
        cart.add("pen", "1.10", 3)
        self.assertEqual(cart.subtotal(), Decimal("3.30"))

    def test_total_without_discounts(self):
        cart = Cart()
        cart.add("pen", "2.50", 2)
        self.assertEqual(cart.total(), 5.0)

    def test_with_coupon(self):
        cart = Cart()
        cart.add("pen", 10)
        cart.apply_coupon("SAVE10")
        self.assertTrue(cart.total())

    def test_bulk_discount(self):
        cart = Cart()
        cart.add("pen", 1, 11)
        self.assertEqual(cart.bulk_discount(), Decimal("0.05"))


if __name__ == "__main__":
    unittest.main()
