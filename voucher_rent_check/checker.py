from __future__ import annotations
from typing import Any
from decimal import Decimal, localcontext
from fractions import Fraction
from .income import adjusted_income
from .ttp import calculate_ttp, two_places
from .subsidy import calculate_subsidy
from .schema import validate_household


def check_household(data: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    h = validate_household(data, rules)
    # Preserve exact decimal arithmetic even for unusually large valid inputs.
    with localcontext() as context:
        context.prec = max(28, len(str(data)) + len(str(rules)))
        return _check_validated(h, rules)


def _check_validated(h: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    findings = []
    def add(check_id: str, severity: str, expected: Any, stated: Any, message: str) -> None:
        findings.append(dict(check_id=check_id, severity=severity, expected=None if expected is None else str(expected), stated=None if stated is None else str(stated), message=message))
    stated = h['stated']
    name = h['rule_set']
    adjusted, threshold = adjusted_income(h, rules, name)
    if stated['adjusted_income'] != adjusted:
        add('adjusted-income', 'error', adjusted, stated['adjusted_income'], f"expected adjusted_income {adjusted} under {name}, stated {stated['adjusted_income']}")
        for alt in sorted(rules['rule_sets']):
            if alt != name and adjusted_income(h, rules, alt)[0] == stated['adjusted_income']:
                add('adjusted-income', 'info', adjusted, stated['adjusted_income'], f"stated adjusted_income {stated['adjusted_income']} matches rule_set {alt} (expected {adjusted} under {name})")
    ttp, raw, winner = calculate_ttp(h, adjusted)
    raw_text = two_places(raw)
    if stated['ttp'] != ttp:
        add('ttp', 'error', ttp, stated['ttp'], f"expected ttp {ttp} (raw {raw_text}, winner {winner}), stated {stated['ttp']}")
        if stated['ttp'] == Decimal(raw.numerator // raw.denominator):
            add('ttp-rounded-down', 'warn', ttp, stated['ttp'], f"stated ttp {stated['ttp']} equals truncated value of raw {raw_text} (expected {ttp}, winner {winner})")
    ps, gross, hap, share, cap = calculate_subsidy(h, adjusted, ttp, rules)
    pha = h['pha']
    if not pha['exception_area']:
        low, high = map(Decimal, rules['basic_range'])
        for size in sorted({h['voucher_size'], h['unit_size']}):
            value, fmr = pha['payment_standard'][str(size)], pha['fmr'][str(size)]
            if value < low * fmr or value > high * fmr:
                add('payment-standard', 'warn', None, value, f'payment_standard {value} for bedroom size {size} is outside the basic range for fmr {fmr}')
    if stated['payment_standard'] != ps:
        v, u = h['voucher_size'], h['unit_size']
        message = f"expected payment_standard {ps} (lower of voucher_size {v} and unit_size {u}), stated {stated['payment_standard']}"
        if v != u and stated['payment_standard'] == max(pha['payment_standard'][str(v)], pha['payment_standard'][str(u)]):
            message += ' used higher bedroom size'
        add('payment-standard', 'error', ps, stated['payment_standard'], message)
    for key, value in (('hap', hap), ('family_share', share)):
        if stated[key] != value:
            add('hap-and-cap', 'error', value, stated[key], f"expected {key} {value}, stated {stated[key]}")
    if h['initial_occupancy'] and gross > ps and Fraction(share) > cap:
        add('over-40-percent', 'error', two_places(cap), share, f'family_share {share} exceeds 40% cap {two_places(cap)} at initial occupancy (gross_rent {gross} > payment_standard {ps})')
    status = 'error' if any(f['severity'] == 'error' for f in findings) else 'warn' if any(f['severity'] == 'warn' for f in findings) else 'ok'
    computed = dict(adjusted_income=str(adjusted), effective_medical_threshold=str(threshold), ttp=str(ttp), ttp_raw=raw_text, ttp_winner=winner, payment_standard=str(ps), gross_rent=str(gross), hap=str(hap), family_share=str(share), initial_occupancy_cap=two_places(cap))
    return dict(status=status, rule_set=name, computed=computed, findings=findings)
