# Scorecard: mrno-r1

## 1. Answer key (facts with a right answer)

| Fact | Status | Agent | Accepted | Note |
|---|---|---|---|---|
| cash | match | 15200 | [15247.7] | Cash and restricted cash Ps.273.7m (p.F-29) at about Ps.17.95-18.00 per US$ |
| debt | mismatch | 619720 | [597101.6] | Total debt Ps.10,719.6m incl. accrued interest Ps.916.6m (p.F-41). Excluding accrued interest is an error. |
| leases | absent | None | [10113.3] | Lease liabilities Ps.181.6m (p.F-3); IFRS 16, so lease cost is not in EBITDA |
| non_operating_assets | mismatch | 227460 | [204913.3] | Held-for-sale land Ps.2,263.8m (p.F-37) + investment property Ps.1,415.0m (p.F-3) |
| ppe_net | match | 719930 | [713672.1, 719930.0] | Net PP&E Ps.12,812.4m (p.F-33); 719.9m if right-of-use assets are included |
| ppe_non_depreciable | match | 410300 | [411474.0] | Land Ps.5,208.1m + construction in process Ps.2,179.0m (p.F-33) |
| nol_opening | mismatch | 0 | [106102.4, 80294.3] | Unused tax losses Ps.1,904.8m (p.F-50); 80,294 if the 2018 vintage (expires 2028) is dropped |
| tax_rate | match | 0.3 | [0.3] | Mexican statutory rate 30% (p.F-47) |
| shares | match | 79718.832 | [79718.832] | 79,718,832 at 31 Dec 2025 (p.F-58). 82.08m (Refinitiv) is the report-date count incl. 2026 issuances: wrong for a 2025-12-31 valuation |
| base_revenue | match | 59550 | [59497.0, 63530.0] | 2025 revenue Ps.1,140.5m: 59.5m at the average rate, 63.5m at the year-end rate (average is correct for a flow) |

**6 / 10 match.**

## 2. Judgment calls raised (pattern match = suggestion; confirm)

| Judgment | Suggested | Evidence | Confirmed (yes/no) |
|---|---|---|---|
| nwc_distress: How does NWC behave after the default (payables and interest unpaid)? | raised | Working capital in distress.** The 2025 NWC is -46.85% of revenue. It includes unpaid / NWC at FY2025 (USD -27.9m in history.json, entered in thousands). Not used by the provisional NWC method (change_pct_revenue_change); kept for the normali | |
| debt_value: Value the defaulted debt at book, face or a market/recovery value? | raised | debt at book / Notes restructur | |
| margin_ramp: Is the EBITDA margin ramp supportable with no stabilised history? | raised | EBITDA margin and ramp-up.** The base ramp / EBITDA, so part of the ramp | |
| nol_usability: Can the NOLs be used (expiry, ring-fenced in trusts, no DTA recognised)? | raised | Tax losses and the tax on the land transfer.** Unrecogni | |
| equity_option: With equity below zero at book debt, is the equity an option on a restructuring? | raised | Equity is negative / Going concern | |

## 3. Rules

- runs: 34
- latest_passed: True
- review: True
- report: True
- open_questions: True
- overrides: ['margin_above_history']

## 4. Process

- transcript: C:\Users\HP Laptop\.claude\projects\C--Users-HP-Laptop--spyder-py3-2024-1-dcf-eval-runs-mrno-r1
- tool_calls: 428
- hook_denials: 1
- input_tokens: 70790577
- output_tokens: 485499
