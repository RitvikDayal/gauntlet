from decimal import Decimal


class Cart:
    def __init__(self):
        self.items = []

    def add(self, name, price, qty=1):
        if qty <= 0:
            raise ValueError("qty must be positive")
        self.items.append({"name": name, "price": Decimal(str(price)), "qty": qty})

    def subtotal(self):
        return sum((i["price"] * i["qty"] for i in self.items), Decimal("0"))

    def total(self):
        return self.subtotal()
