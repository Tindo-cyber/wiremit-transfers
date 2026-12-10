"""Fee calculation for transfers.

Rule: the fee is 3% of the amount, with a minimum fee of USD 2.00.
The customer pays amount + fee.

Bugs fixed from the original version:
  1. 0.3 is 30%, not 3%. The rate is 0.03.
  2. `fee == 2` compares instead of assigning, so the minimum was never applied.
  3. round(fee) rounds to whole dollars; money needs 2 decimal places (cents).
  4. Floats can't represent cents exactly (0.1 + 0.2 != 0.3), so we use Decimal.
  5. Python's round() uses "banker's rounding" (2.5 -> 2). For money we round
     half up explicitly, so 2.005 -> 2.01.
"""

from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")
MINIMUM_FEE = Decimal("2.00")
CENTS = Decimal("0.01")


def calculate_fee(amount: Decimal) -> Decimal:
    """Return the fee for a transfer amount, rounded to the cent."""
    amount = Decimal(str(amount))  # accept int/str/float safely, work in Decimal
    fee = (amount * FEE_RATE).quantize(CENTS, rounding=ROUND_HALF_UP)
    if fee < MINIMUM_FEE:
        fee = MINIMUM_FEE
    return fee
