from __future__ import annotations
import copy
import io
import json
import subprocess
import sys
import unittest
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch

from voucher_rent_check.checker import check_household
from voucher_rent_check.cli import main
from voucher_rent_check.income import adjusted_income
from voucher_rent_check.rules import load_rules, validate_rules
from voucher_rent_check.schema import InputError, load_json, parse_json, validate_household
from voucher_rent_check.ttp import calculate_ttp


class VoucherTests(unittest.TestCase):
    def setUp(self):
        self.rules = load_rules()
        self.h = load_json('samples/clean.json')

    def result(self, **changes):
        h = copy.deepcopy(self.h)
        h.update(changes)
        return check_household(h, self.rules)

    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', '-m', 'voucher_rent_check', *args], capture_output=True, text=True)

    def test_family_of_3_hotma_2027(self):
        result = self.result()
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['computed'], {'adjusted_income':'26550', 'effective_medical_threshold':'0.10', 'ttp':'664', 'ttp_raw':'663.75', 'ttp_winner':'30_pct_monthly_adjusted', 'payment_standard':'1500', 'gross_rent':'1570', 'hap':'836', 'family_share':'734', 'initial_occupancy_cap':'885.00'})

    def test_same_family_pre_hotma_and_2026(self):
        for name, adjusted, ttp, hap in [('pre_hotma', '26640', '666', '834'), ('hotma_2026', '26600', '665', '835')]:
            with self.subTest(name=name):
                c = self.result(rule_set=name)['computed']
                self.assertEqual((c['adjusted_income'], c['ttp'], c['hap']), (adjusted, ttp, hap))

    def test_pre_hotma_value_in_2027_is_info(self):
        h = copy.deepcopy(self.h); h['stated']['adjusted_income'] = 26640
        findings = check_household(h, self.rules)['findings']
        self.assertEqual([(f['check_id'], f['severity']) for f in findings], [('adjusted-income', 'error'), ('adjusted-income', 'info')])
        self.assertIn('pre_hotma', findings[1]['message'])

    def test_40_percent_cap_breach(self):
        result = self.result(rent_to_owner=1680)
        self.assertEqual((result['computed']['hap'], result['computed']['family_share']), ('836', '964'))
        self.assertIn('over-40-percent', [f['check_id'] for f in result['findings']])

    def test_elderly_medical_thresholds(self):
        for rule, month, expected in [('hotma_2027', None, '486'), ('hotma_2027', 0, '466'), ('hotma_2027', 12, '478'), ('pre_hotma', None, '460')]:
            c = self.result(annual_income=20000, dependents=0, child_care=0, elderly_or_disabled_family=True, medical_attendant_expenses=1800, rule_set=rule, phase_in_month=month)['computed']
            self.assertEqual(c['ttp'], expected)

    def test_min_rent_wins_at_zero_income(self):
        c = self.result(annual_income=0)['computed']
        self.assertEqual((c['ttp'], c['ttp_winner']), ('50', 'min_rent'))

    def test_ttp_half_dollar_rounds_up(self):
        c = self.result(annual_income=29990)['computed']
        self.assertEqual((c['ttp_raw'], c['ttp']), ('663.50', '664'))

    def test_large_money_string_reports_ttp(self):
        h = copy.deepcopy(self.h)
        h.update(annual_income='4' + '0' * 4999, dependents=0, child_care=0)
        raw = '1' + '0' * 4998 + '.00'
        result = check_household(h, self.rules)
        self.assertEqual(result['computed']['ttp_raw'], raw)
        self.assertEqual(result['computed']['ttp_winner'], '30_pct_monthly_adjusted')
        output = io.StringIO()
        with patch('voucher_rent_check.cli.load_json', return_value=h), redirect_stdout(output):
            status = main(['large.json'])
        self.assertEqual(status, 1)
        self.assertIn('raw ' + raw + ', winner 30_pct_monthly_adjusted', output.getvalue())

    def test_payment_standard_lower_of_sizes(self):
        h = copy.deepcopy(self.h); h['unit_size'] = 3; h['stated']['payment_standard'] = 1900
        r = check_household(h, self.rules)
        self.assertEqual(r['computed']['payment_standard'], '1500')
        self.assertTrue(any('higher bedroom size' in f['message'] for f in r['findings']))

    def test_bad_rule_set_exit_2(self):
        r = self.cli('samples/invalid.json'); self.assertEqual((r.returncode, r.stdout), (2, ''))

    def test_cli_clean_sample_exit_0(self):
        r = self.cli('samples/clean.json'); self.assertEqual((r.returncode, r.stdout), (0, ''))
        r = self.cli('--json', 'samples/clean.json'); self.assertEqual(json.loads(r.stdout)['files'][0]['status'], 'ok')

    def test_cli_bad_sample_exit_1(self):
        r = self.cli('samples/bad.json')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.splitlines(), [
            'samples/bad.json: adjusted-income error: expected adjusted_income 26550 under hotma_2027, stated 26640',
            'samples/bad.json: adjusted-income info: stated adjusted_income 26640 matches rule_set pre_hotma (expected 26550 under hotma_2027)',
            'samples/bad.json: ttp error: expected ttp 664 (raw 663.75, winner 30_pct_monthly_adjusted), stated 663',
            'samples/bad.json: ttp-rounded-down warn: stated ttp 663 equals truncated value of raw 663.75 (expected 664, winner 30_pct_monthly_adjusted)',
            'samples/bad.json: payment-standard error: expected payment_standard 1500 (lower of voucher_size 2 and unit_size 3), stated 1900 used higher bedroom size',
            'samples/bad.json: hap-and-cap error: expected hap 836, stated 1237',
            'samples/bad.json: hap-and-cap error: expected family_share 964, stated 563',
            'samples/bad.json: over-40-percent error: family_share 964 exceeds 40% cap 885.00 at initial occupancy (gross_rent 1800 > payment_standard 1500)'])

    def test_ttp_rounded_down_warn_and_error(self):
        h = copy.deepcopy(self.h); h['stated']['ttp'] = 663
        f = check_household(h, self.rules)['findings']
        self.assertEqual([(x['check_id'], x['severity']) for x in f], [('ttp', 'error'), ('ttp-rounded-down', 'warn')])
        self.assertTrue(all('30_pct_monthly_adjusted' in x['message'] for x in f))

    def test_ttp_ten_percent_welfare_and_tie_break(self):
        h = validate_household(self.h, self.rules)
        self.assertEqual(calculate_ttp(h, Decimal(0))[2], '10_pct_monthly_income')
        h['welfare_rent'] = Decimal(400)
        self.assertEqual(calculate_ttp(h, Decimal(0))[2], 'welfare_rent')
        h['annual_income'] = Decimal(6000); h['welfare_rent'] = Decimal(50)
        self.assertEqual(calculate_ttp(h, Decimal(2000))[2], '30_pct_monthly_adjusted')
        self.assertEqual(calculate_ttp(h, Decimal(0))[2], '10_pct_monthly_income')
        h['annual_income'] = Decimal(0)
        self.assertEqual(calculate_ttp(h, Decimal(0))[2], 'welfare_rent')

    def test_phase_in_boundaries_and_hardship(self):
        for month, expected in [(11, '0.05'), (12, '0.075'), (23, '0.075'), (24, '0.10')]:
            self.assertEqual(self.result(phase_in_month=month)['computed']['effective_medical_threshold'], expected)
        self.assertEqual(self.result(phase_in_month=15, hardship=True)['computed']['effective_medical_threshold'], '0.05')
        self.assertEqual(self.result(rule_set='pre_hotma', phase_in_month=0, hardship=True)['computed']['effective_medical_threshold'], '0.03')

    def test_medical_cap_non_elderly_and_rounding(self):
        h = copy.deepcopy(self.h); h.update(annual_income=20000, dependents=0, child_care=0, medical_attendant_expenses=4000, attendant_earned_income_cap=500)
        self.assertEqual(check_household(h, self.rules)['computed']['adjusted_income'], '19500')
        h['elderly_or_disabled_family'] = True
        self.assertEqual(check_household(h, self.rules)['computed']['adjusted_income'], '18925')
        h.update(elderly_or_disabled_family=False, attendant_earned_income_cap=None)
        self.assertEqual(check_household(h, self.rules)['computed']['adjusted_income'], '20000')
        h['child_care'] = 30000
        self.assertEqual(check_household(h, self.rules)['computed']['adjusted_income'], '0')
        h.update(annual_income=20001, child_care=0, elderly_or_disabled_family=True, medical_attendant_expenses=1800, phase_in_month=12)
        self.assertEqual(check_household(h, self.rules)['computed']['adjusted_income'], '19126')

    def test_payment_standard_basic_range_and_exception(self):
        h = copy.deepcopy(self.h); h['pha']['fmr']['2'] = 1000
        r = check_household(h, self.rules)
        self.assertEqual(r['status'], 'warn')
        h['pha']['exception_area'] = True
        self.assertEqual(check_household(h, self.rules)['status'], 'ok')
        h['pha']['exception_area'] = False; h['pha']['fmr']['2'] = 0
        self.assertEqual(check_household(h, self.rules)['status'], 'warn')

    def test_hap_floor_and_cap_exemptions(self):
        h = copy.deepcopy(self.h); h.update(annual_income=200000, initial_occupancy=False)
        self.assertEqual(check_household(h, self.rules)['computed']['hap'], '0')
        h = copy.deepcopy(self.h); h.update(rent_to_owner=1680, initial_occupancy=False)
        self.assertNotIn('over-40-percent', [f['check_id'] for f in check_household(h, self.rules)['findings']])
        h.update(initial_occupancy=True, rent_to_owner=1380)
        self.assertNotIn('over-40-percent', [f['check_id'] for f in check_household(h, self.rules)['findings']])
        h['rent_to_owner'] = 1601
        self.assertEqual(check_household(h, self.rules)['computed']['family_share'], '885')
        self.assertNotIn('over-40-percent', [f['check_id'] for f in check_household(h, self.rules)['findings']])

    def test_cli_rules_override_json_and_multifile(self):
        r = self.cli('--rules', 'samples/custom_rules.json', '--json', 'samples/clean.json', 'samples/bad.json')
        self.assertEqual(r.returncode, 1)
        data = json.loads(r.stdout); self.assertEqual(data['rules_as_of'], '2026-11-30')
        self.assertEqual([f['status'] for f in data['files']], ['ok', 'error'])
        self.assertEqual(set(data['files'][0]), {'file', 'status', 'rule_set', 'computed', 'findings'})
        r = self.cli('samples/bad.json', 'samples/invalid.json')
        self.assertEqual((r.returncode, r.stdout), (2, ''))

    def test_cli_missing_and_invalid_options_exit_2(self):
        for args in [(), ('--rules',), ('--rules', 'missing', 'samples/clean.json'), ('missing',), ('--unknown', 'samples/clean.json')]:
            with self.subTest(args=args):
                r = self.cli(*args); self.assertEqual((r.returncode, r.stdout), (2, '')); self.assertTrue(r.stderr)

    def test_fail_closed_parser_and_rules_rejections(self):
        for text in ['{', '{"a":1,"a":2}', 'NaN', 'Infinity', '-Infinity', '1e4', '1E-2']:
            with self.subTest(text=text), self.assertRaises(InputError): parse_json(text)
        for change in [lambda h: h.update(dependents=True), lambda h: h.update(annual_income=-1), lambda h: h['pha'].update(min_rent=51), lambda h: h.update(extra=1), lambda h: h.pop('hardship'), lambda h: h['pha']['fmr'].update({'01':1}), lambda h: h['pha']['fmr'].pop('2'), lambda h: h['pha']['payment_standard'].pop('2'), lambda h: h.update(child_care=Decimal('1.001'))]:
            h = copy.deepcopy(self.h); change(h)
            with self.assertRaises(InputError): validate_household(h, self.rules)
        for change in [lambda r: r.update(extra=1), lambda r: r.pop('sources'), lambda r: r.update(as_of='2026-02-30'), lambda r: r['rule_sets']['pre_hotma'].update(dependent=True), lambda r: r.update(phase_in_thresholds=['0.1','0.05','0.1']), lambda r: r.update(initial_occupancy_cap='0')]:
            rules = copy.deepcopy(self.rules); change(rules)
            with self.assertRaises(InputError): validate_rules(rules)


if __name__ == '__main__':
    unittest.main()
