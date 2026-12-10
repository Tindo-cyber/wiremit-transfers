from decimal import Decimal

import pytest

from app.fees import calculate_fee


# The five cases from the brief, plus edge cases around the minimum and rounding.
@pytest.mark.parametrize(
    "amount, expected",
    [
        ("10.00", "2.00"),     # brief: 3% = 0.30, minimum applies
        ("50.00", "2.00"),     # brief: 3% = 1.50, minimum applies
        ("66.67", "2.00"),     # brief: 3% = 2.0001, rounds to 2.00
        ("100.00", "3.00"),    # brief
        ("1000.00", "30.00"),  # brief
        ("66.66", "2.00"),     # 1.9998 -> 2.00 (minimum)
        ("66.84", "2.01"),     # 2.0052 -> 2.01, just above the minimum
        ("75.00", "2.25"),     # cents are kept, not rounded to whole dollars
        ("123.50", "3.71"),    # 3.705 rounds half UP to 3.71 (not banker's 3.70)
    ],
)
def test_calculate_fee(amount, expected):
    assert calculate_fee(Decimal(amount)) == Decimal(expected)


def test_fee_has_two_decimal_places():
    assert calculate_fee(Decimal("100")).as_tuple().exponent == -2


def test_accepts_plain_numbers():
    assert calculate_fee(100) == Decimal("3.00")
