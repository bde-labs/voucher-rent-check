from __future__ import annotations
from typing import Any
from decimal import Decimal, ROUND_HALF_UP


def adjusted_income(household: dict[str, Any], rules: dict[str, Any], name: str) -> tuple[Decimal, Decimal]:
    rule = rules['rule_sets'][name]
    thresholds = [Decimal(rule['medical_threshold'])]
    month = household['phase_in_month']
    if month is not None:
        thresholds.append(Decimal(rules['phase_in_thresholds'][0 if month < 12 else 1 if month < 24 else 2]))
    if household['hardship']:
        thresholds.append(Decimal(rules['hardship_threshold']))
    threshold = min(thresholds)
    excess = max(Decimal(0), household['medical_attendant_expenses'] - threshold * household['annual_income'])
    cap = household['attendant_earned_income_cap']
    if cap is not None:
        medical = min(excess, cap)
    elif household['elderly_or_disabled_family']:
        medical = excess
    else:
        medical = Decimal(0)
    deductions = Decimal(rule['dependent'] * household['dependents'] + (rule['elderly_disabled'] if household['elderly_or_disabled_family'] else 0)) + medical + household['child_care']
    return max(Decimal(0), household['annual_income'] - deductions).quantize(Decimal('1'), rounding=ROUND_HALF_UP), threshold
