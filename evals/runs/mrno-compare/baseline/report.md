# Murano Global Investments PLC (MRNO): DCF valuation

Valuation date: 2025-12-31. Currency: USD. Units: USD thousands, unless stated. Information cut-off: 2026-06-21.
Model: `dcf_model.py`, which writes `results.yaml` and `model_output.csv`. Sensitivities: `scenarios.py`. Owner decisions: `OPEN_QUESTIONS.md`.

## 1. Result

| Item | USD k |
|---|---|
| PV of explicit FCFF 2026–2035 (mid-year) | 49,672 |
| PV of terminal value (Gordon, g = 3%) | 62,534 |
| **Enterprise value (operating hotels)** | **112,207** |
| + Cash (includes restricted cash) | 15,248 |
| + Non-operating assets | 365,301 |
| − Debt at claim value (third-party + related parties, includes accrued interest) | (620,639) |
| − Lease liabilities (IFRS 16) | (10,113) |
| − Other claims | (50,198) |
| **Equity value** | **(188,195)** |
| Shares at 31-Dec-2025 (k) | 79,718.832 |
| **Value per share (arithmetic)** | **−2.36 USD** |

The claims are larger than the value of the assets on a DCF basis. Thus the economic value of the ordinary shares is about **zero**. Any market value is an option on a successful restructuring and recovery. At YE the market cap was about US$46m (0.58 USD/share, Refinitiv). The arithmetic negative value is in results.yaml. Question 0 in OPEN_QUESTIONS.md covers the floor or option-value treatment.

**Cross-check against the appraisals.** The 20-F appraisals value the Insurgentes 421 complex at US$92.3m and the GIC I hotel at US$326.4m (CBRE). That is a total of US$418.7m, against our DCF EV of US$112.2m. If you use the appraisals in place of the DCF, equity is +US$118m (+1.48/share). The DCF result is lower for three reasons:

- Reported 2025 EBITDA is negative (−US$6.4m). Normalised EBITDA is only about +US$0.7m.
- The Cancun hotel failed its 1.0x DSCR test in Q1-2025 and defaulted on the Notes coupon in Sep-2025.
- Large parts of the appraisals use cost and comparables methods, not cash flows.

The EV splits approximately as follows (standalone segment PVs before corporate costs; ΔNWC and the 2026 opening-capex timing are ignored):

- Mexico City: about US$83m, against an appraisal of US$92.3m. These values are close.
- Cancun: about US$92m before the US$12.9m completion capex, against CBRE's US$326.4m.
- Corporate costs: about −US$50m in PV.

Thus almost all of the difference is in Cancun. The difference between the forecast cash flows and the Cancun appraisal is the most important judgement in this valuation.

### Sensitivity (value per share, USD)

| WACC \ g | 2.0% | 3.0% | 4.0% |
|---|---|---|---|
| 9.62% | −2.26 | −2.12 | −1.93 |
| 10.62% | −2.46 | **−2.36** | −2.23 |
| 11.62% | −2.62 | −2.55 | −2.45 |

Each open question has a value impact in OPEN_QUESTIONS.md. No single provisional choice makes equity positive. Only the appraisal-based hotel values make it positive.

## 2. Forecast (USD k)

| | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 | 2032 | 2033 | 2034 | 2035 |
|---|---|---|---|---|---|---|---|---|---|---|
| Revenue | 59,666 | 74,452 | 79,863 | 84,517 | 88,012 | 91,092 | 94,280 | 97,376 | 100,297 | 103,306 |
| EBITDA | (705) | 5,524 | 9,812 | 13,596 | 16,088 | 17,708 | 18,353 | 18,971 | 19,540 | 20,126 |
| D&A | 15,000 | 13,678 | 12,355 | 11,033 | 9,711 | 8,388 | 7,066 | 5,744 | 4,422 | 3,099 |
| EBIT | (15,705) | (8,154) | (2,543) | 2,563 | 6,377 | 9,320 | 11,287 | 13,227 | 15,118 | 17,027 |
| Cash tax | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Capex | 12,135 | 4,820 | 2,396 | 2,536 | 2,640 | 2,733 | 2,828 | 2,921 | 3,009 | 3,099 |
| ΔNWC | (6) | (739) | (271) | (233) | (175) | (154) | (159) | (155) | (146) | (150) |
| FCFF | (12,835) | 1,444 | 7,687 | 11,293 | 13,622 | 15,130 | 15,684 | 16,204 | 16,677 | 17,177 |

The forecast is 10 years long, so that the terminal year is a stabilised year and not a ramp-up year. The terminal FCFF uses the full 30% tax, because the tax losses expire by 2035. It also sets D&A equal to capex. As a result, terminal FCFF (12.4m) is lower than the 2035 FCFF.

## 3. Main assumptions and sources

**Base year.** Source: 20-F P&L, converted at the 2025 average rate of 19.15 MXN/USD.
- Revenue was Ps1,140.5m (US$59.6m). This matches Refinitiv (59.55m).
- By hotel (Item 5): Vivid/GIC I Ps561.5m, Andaz Ps412.5m, Mondrian Ps192.8m. These add to Ps1,166.8m. We scaled them down by 2.3% to reconcile with reported revenue.
- Reported EBITDA was −Ps121.8m (−US$6.4m). This equals revenue less opex of Ps1,550.7m plus D&A of Ps288.4m. It agrees with Refinitiv (−6.36).
- Normalised EBITDA is about +US$0.7m. We added back loan-cost amortisation in "Other costs" (Ps30.3m), about Ps100m of restructuring advisory fees in "Fees" (provisional), and donations.
- We did not use the company's "Adjusted EBITDA" (Refinitiv 76.7m), because it includes the Ps1,354m FX gain.

**Segments.**
- *Mexico City (Andaz 213 + Mondrian 183 keys).* USD revenue grows 5% in 2026 and falls to 3% by 2033. Owner EBITDA margin goes from 18% to 25% by 2030. Owner EBITDA is after operator fees and the FF&E reserve, which is expensed. The appraiser's DCF uses a 12.5% discount rate, 4.6% long-term growth, and 70–72.5% occupancy. Our cash flows give a value for this segment in the same range as the appraisal (US$92.3m).
- *Cancun GIC I.* The hotel has 400 keys in 2026. The operator changes from Hyatt to Ennismore/Mondrian in Q3-2026. From 2027 the hotel has 566 keys, after the 166-key completion under the GMP contract (20-F note 1, Item 4). Revenue per key starts at 0.95x the 2025 level (US$71.6k/key) and rises to 1.23x by 2030, then grows 3–3.5%/yr. The margin goes from −2% to 25% by 2031.
- *Corporate.* Corporate costs are US$6.0m in 2026, when the restructuring is still in progress, and US$4.5m in 2027. After that they grow 3%/yr.

**Capex.**
- Hotel-completion GMP: US$15.0m including VAT (US$12.9m ex-VAT), paid 80/20 in 2026–27.
- Structural and renovation capex: 3% of revenue. This is in addition to the FF&E reserve, which is already in opex.
- D&A fades from US$15.0m to the capex level by 2035.

**Working capital and tax.**
- Operating NWC is −5% of revenue.
- The tax rate is 30% (Mexico). Unrecognised tax losses are Ps1,905m (US$106m; note 13; expire 2028–2035). They shield all explicit-year cash tax.

**WACC: 10.62%.** We use USD CAPM plus a country risk premium.
- Risk-free rate: 4.18% (UST 10y close on 31-Dec-2025, H.15).
- ERP: 4.5% (Damodaran Jan-2026 implied ERP, reported as 4.2–4.6%).
- Mexico CRP: 2.46% (Jan-2026, secondary source).
- Unlevered beta: 0.90 (lodging). Relevered at a target debt weight of 45%, it is 1.415. Ke = 13.0%.
- Kd: 11% (coupon on the 2031 Senior Notes).
- We did not use market weights. The market cap is US$46m against about US$620m of debt, so market weights describe distress, not a financing policy.

**Bridge.** We convert the balance sheet at 17.9528 MXN/USD.
- *Debt (620.6m):*
  - Third-party debt is Ps10,719.6m, which includes Ps916.6m of accrued interest.
  - We add back Ps224.5m of unamortised issue costs to get the claim value.
  - Related-party loans are Ps198.1m.
  - All third-party debt is current because of defaults: the Notes, NAFIN, Bancomext, ALG, Exitus and Finamo.
- *Leases:* Ps181.6m.
- *Non-operating assets (365.3m):*
  - Held-for-sale Cancun units 3 and 5 at book: 126.1m. These are planned as payment in kind to NAFIN and Finamo. That debt stays gross.
  - Bajamar investment property: 78.8m less a 30% haircut.
  - GIC I condos: CBRE value 134.3m, less the US$36.8m ex-VAT GMP to complete them, less a 20% realisation haircut. This gives 78.0m.
  - GIC II and other land: PP&E less the appraised hotels, the condos, FF&E and the beach club, less a 30% haircut. This gives 82.8m.
  - VAT receivable: 23.2m.
- *Other claims (50.2m):*
  - Trade payables above 10% of revenue (31.6m).
  - Customer advances (10.9m).
  - Deferred underwriting fee (3.0m).
  - Unrecognised Exitus equity kicker (3.1m).
  - Warrant liability, employee benefits, and tax/PTU payable.
- *Shares:* 79,718,832 at 31-Dec-2025 (20-F Item 7, note 17).
  - Refinitiv shows 82.08m. That is the count at the report date and includes the SEPA shares issued in 2026.
  - The 16.8m warrants have a US$11.50 strike, which is far out of the money. They are therefore a claim at fair value, not dilution.

## 4. Data issues found

- The Refinitiv YE-2025 share count (82.08m) is the count at the 20-F report date. The 20-F gives 79.72m at 31-Dec-2025.
- The 20-F note 7 total for held-for-sale is Ps2,267.8m. Its components add to Ps2,263.8m, which also matches the balance sheet. We used the balance sheet figure.
- The 2024 comparatives in Item 5 differ from the F-pages. D&A is 329.8 against 319.8, and other costs are 107.5 against 98.2. The totals are the same.
- The Refinitiv income-statement sheet has stray cells next to the revenue rows. They are growth ratios, not data. We ignored them.

## 5. Risks

1. **Going concern and restructuring.** The auditor reports substantial doubt about going concern. The Company defaulted on the US$300m 11% Notes (Sep-2025 and Mar-2026 coupons), the Finamo loans (enforcement proceedings since Oct-2025), the ALG, NAFIN and Exitus loans, and the Coppel lease. The term sheet (Mar-2026) extends the Notes to 2032 with PIK interest, so the claims will grow. A failed restructuring could mean enforcement on the collateral, which would leave nothing for equity.
2. **Operating risk in Cancun.** The hotel is changing operator, from Hyatt to Ennismore, and from adults-only all-inclusive to the Mondrian lifestyle model. The 20-F gives no KPI data (occupancy or ADR). The Cancun case moves the value by ±0.45/share.
3. **Appraisal risk.** Most of the asset value is Level-3 appraisals: the hotels, land and condos. Revaluations in 2025 were −Ps3.8bn. Condo sales are planned to repay the New Notes through an escrow. Lower prices or slower sales would reduce recoveries.
4. **Dilution.** The SEPA allows up to US$500m of share issuance, and 51.9m shares are registered. A Nasdaq minimum-bid deficiency notice was received in Apr-2026. A possible corporate reorganisation could hurt ordinary shareholders (20-F risk factor).
5. **FX.** About 95% of the debt is in USD, but most opex is in MXN. A stronger peso cuts USD margins at the Mexico City hotels.
6. **Governance and related parties.** The Company has related-party loans and guarantees from the controlling shareholder (Sacal family). It also had a Bitcoin-treasury project in 2025, which it later paused.
