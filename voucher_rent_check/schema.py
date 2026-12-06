from __future__ import annotations
from typing import Any, NoReturn, Optional, Sequence, Union

import json
import re
from decimal import Decimal
from pathlib import Path


class InputError(ValueError):
    pass


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError('duplicate key: ' + key)
        result[key] = value
    return result


def _float(raw: str) -> Decimal:
    if not re.fullmatch(r'-?[0-9]+\.[0-9]+', raw):
        raise InputError('scientific notation is not allowed')
    return Decimal(raw)


def _constant(raw: str) -> NoReturn:
    raise InputError('invalid JSON constant: ' + raw)


def parse_json(text: str) -> Any:
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_float=_float, parse_constant=_constant)
    except (ValueError, TypeError, RecursionError) as exc:
        raise InputError('invalid JSON: ' + str(exc)) from exc


def load_json(path: Union[str, Path]) -> Any:
    try:
        return parse_json(Path(path).read_text(encoding='utf-8'))
    except (OSError, UnicodeError) as exc:
        raise InputError('cannot read ' + str(path) + ': ' + str(exc)) from exc


def exact(obj: Any, keys: Sequence[str], name: str) -> None:
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise InputError(name + ' has missing or unknown keys')


def integer(value: Any, name: str) -> int:
    if type(value) is not int or value < 0:
        raise InputError(name + ' must be a non-negative integer')
    return value


def money(value: Any, name: str, nullable: bool = False) -> Optional[Decimal]:
    if value is None and nullable:
        return None
    if type(value) is int and value >= 0:
        return Decimal(value)
    if isinstance(value, Decimal) and value.is_finite() and value >= 0 and value.as_tuple().exponent >= -2:
        return value
    if isinstance(value, str) and re.fullmatch(r'[0-9]+(?:\.[0-9]{1,2})?', value):
        return Decimal(value)
    raise InputError(name + ' must be a non-negative money amount')


def validate_household(data: Any, rules: dict[str, Any]) -> dict[str, Any]:
    keys = ('rule_set annual_income dependents elderly_or_disabled_family medical_attendant_expenses attendant_earned_income_cap child_care phase_in_month hardship welfare_rent pha voucher_size unit_size rent_to_owner utility_allowance initial_occupancy stated').split()
    exact(data, keys, 'household')
    result = dict(data)
    if not isinstance(data['rule_set'], str) or data['rule_set'] not in rules['rule_sets']:
        raise InputError('unknown rule_set')
    for key in ('dependents', 'voucher_size', 'unit_size'):
        integer(data[key], key)
    if data['phase_in_month'] is not None:
        integer(data['phase_in_month'], 'phase_in_month')
    for key in ('elderly_or_disabled_family', 'hardship', 'initial_occupancy'):
        if type(data[key]) is not bool:
            raise InputError(key + ' must be a boolean')
    for key in ('annual_income', 'medical_attendant_expenses', 'attendant_earned_income_cap', 'child_care', 'welfare_rent', 'rent_to_owner', 'utility_allowance'):
        result[key] = money(data[key], key, key in ('attendant_earned_income_cap', 'welfare_rent'))
    pha = data['pha']
    exact(pha, ('min_rent', 'fmr', 'payment_standard', 'exception_area'), 'pha')
    result['pha'] = dict(pha)
    result['pha']['min_rent'] = money(pha['min_rent'], 'min_rent')
    if result['pha']['min_rent'] > rules['min_rent_max']:
        raise InputError('min_rent exceeds maximum')
    if type(pha['exception_area']) is not bool:
        raise InputError('exception_area must be a boolean')
    for key in ('fmr', 'payment_standard'):
        table = pha[key]
        if not isinstance(table, dict) or not table:
            raise InputError(key + ' must be a non-empty object')
        for size, value in table.items():
            if not isinstance(size, str) or not re.fullmatch(r'0|[1-9][0-9]*', size):
                raise InputError('invalid bedroom size')
            integer(value, key)
        if any(str(data[size]) not in table for size in ('voucher_size', 'unit_size')):
            raise InputError(key + ' missing required bedroom size')
    exact(data['stated'], ('adjusted_income', 'ttp', 'payment_standard', 'hap', 'family_share'), 'stated')
    result['stated'] = {key: money(value, 'stated.' + key) for key, value in data['stated'].items()}
    return result
