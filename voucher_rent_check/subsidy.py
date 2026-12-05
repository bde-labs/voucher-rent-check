from __future__ import annotations
from typing import Any
from decimal import Decimal
from fractions import Fraction


def calculate_subsidy(h: dict[str, Any], adjusted: Decimal, ttp: Decimal, rules: dict[str, Any]) -> tuple[Decimal, Decimal, Decimal, Decimal, Fraction]:
    pha = h['pha']
    ps = min(pha['payment_standard'][str(h['voucher_size'])], pha['payment_standard'][str(h['unit_size'])])
    ps = Decimal(ps)
    gross = h['rent_to_owner'] + h['utility_allowance']
    hap = max(Decimal(0), min(ps - ttp, gross - ttp))
    return ps, gross, hap, gross - hap, Fraction(adjusted) * Fraction(rules['initial_occupancy_cap']) / 12
