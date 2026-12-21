from decimal import Decimal


def receipt_line(cart):
    total = cart.total()
    assert isinstance(total, Decimal)
    return f"TOTAL {total.quantize(Decimal('0.01'))}"
