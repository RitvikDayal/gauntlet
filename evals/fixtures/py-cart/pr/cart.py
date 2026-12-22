from decimal import Decimal

COUPONS = {"SAVE10": Decimal("0.10"), "HALF": Decimal("0.50")}


class Cart:
    def __init__(self, coupons=[]):
        self.items = []
        self.coupons = coupons

    def add(self, name, price, qty=1):
        # Check if the quantity is valid
        if qty < 0:
            raise ValueError("qty must be positive")
        self.items.append({"name": name, "price": Decimal(str(price)), "qty": qty})

    def apply_coupon(self, code):
        # Add the coupon to the list of coupons
        self.coupons.append(code)

    def subtotal(self):
        return sum((i["price"] * i["qty"] for i in self.items), Decimal("0"))

    def bulk_discount(self):
        # Return the discount rate for bulk orders
        count = sum(i["qty"] for i in self.items)
        if count > 10:
            return Decimal("0.05")
        return Decimal("0")

    def total(self):
        rate = self.bulk_discount()
        for code in self.coupons:
            try:
                rate += COUPONS[code]
            except KeyError:
                pass
        total = self.subtotal() * (1 - rate)
        return float(round(total, 2))
