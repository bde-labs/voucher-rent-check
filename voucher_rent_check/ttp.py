from __future__ import annotations
from typing import Any, Union
from decimal import Decimal
from fractions import Fraction


def calculate_ttp(household: dict[str, Any], adjusted: Decimal) -> tuple[Decimal, Fraction, str]:
    candidates = [('30_pct_monthly_adjusted', Fraction(adjusted) * Fraction(3, 10) / 12), ('10_pct_monthly_income', Fraction(household['annual_income']) * Fraction(1, 10) / 12)]
    if household['welfare_rent'] is not None:
        candidates.append(('welfare_rent', Fraction(household['welfare_rent'])))
    candidates.append(('min_rent', Fraction(household['pha']['min_rent'])))
    winner, value = candidates[0]
    for name, candidate in candidates[1:]:
        if candidate > value:
            winner, value = name, candidate
    rounded = Decimal((value.numerator * 2 + value.denominator) // (2 * value.denominator))
    return rounded, value, winner


def two_places(value: Union[Decimal, Fraction, int]) -> str:
    value = Fraction(value)
    cents = (value.numerator * 200 + value.denominator) // (2 * value.denominator)
    return '{}.{:02d}'.format(Decimal(cents // 100), cents % 100)
