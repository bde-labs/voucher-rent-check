from __future__ import annotations
from typing import Optional, Sequence
import argparse
import json
import sys
from .schema import InputError, load_json
from .rules import load_rules
from .checker import check_household


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog='voucher-rent-check')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--rules')
    parser.add_argument('files', nargs='+')
    args = parser.parse_args(argv)
    try:
        rules = load_rules(args.rules)
        files = []
        for path in args.files:
            result = check_household(load_json(path), rules)
            files.append(dict(file=path, **result))
    except InputError as exc:
        print('error: ' + str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(dict(rules_as_of=rules['as_of'], files=files)))
    else:
        for item in files:
            for finding in item['findings']:
                print("{}: {} {}: {}".format(item['file'], finding['check_id'], finding['severity'], finding['message']))
    return int(any(item['status'] == 'error' for item in files))
