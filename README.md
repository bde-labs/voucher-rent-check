# voucher-rent-check

Verify synthetic HUD Housing Choice Voucher adjusted income, TTP, HAP, family share, and 40% initial occupancy cap calculations offline.

[![Checks](https://github.com/bde-labs/voucher-rent-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/voucher-rent-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx`, install with `pipx`, or run the module from a clone (Python 3.9+, standard library only):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/voucher-rent-check voucher-rent-check path/to/household.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/voucher-rent-check
voucher-rent-check --json path/to/household.json

# Or clone and run on bundled synthetic samples
git clone https://github.com/bde-labs/voucher-rent-check.git && cd voucher-rent-check
python3 -B -m voucher_rent_check samples/clean.json
python3 -B -m voucher_rent_check --json samples/clean.json samples/bad.json
python3 -B -m voucher_rent_check --rules samples/custom_rules.json samples/clean.json
bash check
```

Example output on `samples/bad.json` (exits `1`; clean files produce no output and exit `0`):

```text
samples/bad.json: adjusted-income error: expected adjusted_income 26550 under hotma_2027, stated 26640
samples/bad.json: adjusted-income info: stated adjusted_income 26640 matches rule_set pre_hotma (expected 26550 under hotma_2027)
samples/bad.json: ttp error: expected ttp 664 (raw 663.75, winner 30_pct_monthly_adjusted), stated 663
samples/bad.json: ttp-rounded-down warn: stated ttp 663 equals truncated value of raw 663.75 (expected 664, winner 30_pct_monthly_adjusted)
samples/bad.json: payment-standard error: expected payment_standard 1500 (lower of voucher_size 2 and unit_size 3), stated 1900 used higher bedroom size
samples/bad.json: hap-and-cap error: expected hap 836, stated 1237
samples/bad.json: hap-and-cap error: expected family_share 964, stated 563
samples/bad.json: over-40-percent error: family_share 964 exceeds 40% cap 885.00 at initial occupancy (gross_rent 1800 > payment_standard 1500)
```

## Bundled rule sets

| Rule set | Dependent deduction | Elderly or disabled deduction | Medical threshold |
| --- | ---: | ---: | ---: |
| pre_hotma | $480 | $400 | 3% |
| hotma_2026 | $500 | $550 | 10% |
| hotma_2027 | $525 | $575 | 10% |

## Calculation rules and CLI behavior

- Text output lists findings; clean files have no output. `--json` includes calculated values and findings. `--rules FILE` loads a custom rule table.
- Exit codes are `0` for no errors, `1` for findings with errors, and `2` for invalid inputs. No files are written and no network access is needed.
- The checker applies the lowest applicable medical threshold for phase-in and hardship, then applies an attendant earned income cap when supplied. Adjusted annual income is floored at zero and rounded half up to whole dollars. TTP uses exact fractions for the largest regulatory candidate and rounds half up to whole dollars. HAP and family share use those recomputed figures; the initial occupancy cap comparison is exact. Displayed raw TTP and cap values are rounded to cents.
- Rules summarize 24 CFR 5.611(a), (c), 5.628, 5.630, 982.503(b)-(c), 982.505(b), (c)(1), and 982.508, and HUD Notice PIH 2026-15. Inflation adjustments use HUD CY2026 and CY2027 tables corroborated by Indiana IHCDA Notice RED-26-34. Automated HUD USER fetches returned HTTP 202; the table is bundled for offline use.

## Scope and non-goals

This offline checker compares synthetic Housing Choice Voucher household figures with a bundled rule table. It is a teaching and regression aid, not legal or housing-program advice. PHA policy and HUD guidance control actual decisions. Use synthetic data only.

## Contributing

Bug reports, fixtures, and questions are welcome via [GitHub Issues](https://github.com/bde-labs/voucher-rent-check/issues) and [GitHub Discussions](https://github.com/bde-labs/voucher-rent-check/discussions). Run `bash check` before opening a pull request.
