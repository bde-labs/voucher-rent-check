from __future__ import annotations
from typing import Any, Optional, Union

import datetime
import re
from decimal import Decimal
from pathlib import Path
from .schema import InputError, exact, integer, load_json


def ratio(value: Any, name: str, low: Decimal = Decimal(0), high: Optional[Decimal] = None, exclusive: bool = False) -> Decimal:
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value):
        raise InputError(name + ' must be a decimal string')
    number = Decimal(value)
    if number < low or (exclusive and number == low) or (high is not None and number > high):
        raise InputError(name + ' is out of range')
    return number


def validate_rules(rules: Any) -> dict[str, Any]:
    exact(rules, ('as_of', 'rule_sets', 'phase_in_thresholds', 'hardship_threshold', 'min_rent_max', 'basic_range', 'initial_occupancy_cap', 'sources'), 'rules')
    date = rules['as_of']
    if not isinstance(date, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', date):
        raise InputError('invalid as_of date')
    try:
        datetime.date.fromisoformat(date)
    except ValueError as exc:
        raise InputError('invalid as_of date') from exc
    sets = rules['rule_sets']
    if not isinstance(sets, dict) or not sets:
        raise InputError('rule_sets must be a non-empty object')
    for name, item in sets.items():
        if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9_]+', name):
            raise InputError('invalid rule set name')
        exact(item, ('dependent', 'elderly_disabled', 'medical_threshold'), 'rule set')
        integer(item['dependent'], 'dependent')
        integer(item['elderly_disabled'], 'elderly_disabled')
        ratio(item['medical_threshold'], 'medical_threshold', high=Decimal(1))
    phase = rules['phase_in_thresholds']
    if not isinstance(phase, list) or len(phase) != 3:
        raise InputError('invalid phase_in_thresholds')
    values = [ratio(x, 'phase_in_thresholds', high=Decimal(1)) for x in phase]
    if values != sorted(values):
        raise InputError('phase_in_thresholds must be non-decreasing')
    ratio(rules['hardship_threshold'], 'hardship_threshold', high=Decimal(1))
    integer(rules['min_rent_max'], 'min_rent_max')
    basic = rules['basic_range']
    if not isinstance(basic, list) or len(basic) != 2:
        raise InputError('invalid basic_range')
    low, high = [ratio(x, 'basic_range', exclusive=True) for x in basic]
    if low > high:
        raise InputError('invalid basic_range order')
    ratio(rules['initial_occupancy_cap'], 'initial_occupancy_cap', high=Decimal(1), exclusive=True)
    sources = rules['sources']
    if not isinstance(sources, dict) or not sources or any(not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip() for k, v in sources.items()):
        raise InputError('invalid sources')
    return rules


def load_rules(path: Optional[Union[str, Path]] = None) -> dict[str, Any]:
    return validate_rules(load_json(path if path is not None else Path(__file__).resolve().parent / 'rules.json'))
