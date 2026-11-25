# Divergence report: mrno-r1

| | Reference | Agent | Difference |
|---|---|---|---|
| EV | 104,529.9 | 101,064.6 | -3,465.3 |
| Equity | -297,001.1 | -327,835.4 | -30,834.3 |
| Per share | -3.726 | -4.112 | -0.3868 |
| WACC | 0.1169 | 0.1062 | -0.0107 |

## Attribution (agent's component swapped into the reference, one at a time)

| # | Component | Method change | dEV | dEquity | dPer share | Material |
|---|---|---|---|---|---|---|
| D1 | Forecast (horizon 5 -> 10 years) | nwc: level_pct_revenue -> change_pct_revenue_change | -18,364.0 | -18,364.0 | -0.2304 | yes |
| D2 | Timing and dates | - | 5,939.8 | 5,939.8 | 0.07451 | yes |
| D3 | WACC | - | 13,942.4 | 13,942.4 | 0.1749 | yes |
| D4 | Terminal value | - | -1,663.4 | -1,663.4 | -0.02087 | no |
| D5 | Bridge: cash | - | - | -47.7 | -0.0005984 | no |
| D6 | Bridge: non_operating_assets | - | - | 22,546.7 | 0.2828 | yes |
| D7 | Bridge: debt | - | - | -22,618.4 | -0.2837 | yes |
| D8 | Bridge: lease_liabilities | - | - | 10,113.3 | 0.1269 | yes |
| D9 | Bridge: other_claims | - | - | -37,362.9 | -0.4687 | yes |
|  | Interaction (EV not explained one at a time) |  | -3,320.2 |  |  |  |

## Material differences and the agent's reasons

### D1. Forecast (horizon 5 -> 10 years)

Value effect: dEV -18,364.0, dEquity -18,364.0, dPer share -0.2304. Method: nwc: level_pct_revenue -> change_pct_revenue_change.

- `forecast.nwc.method`: reference level_pct_revenue | agent change_pct_revenue_change
  - source: `setting`
  - rationale: (setting; see the agent's notes)
- `base.ppe_net`: reference 713,672.1 | agent 719,930.0
  - source: `derived:ppe_net_last`
  - rationale: Net PP&E incl. right-of-use assets at FY2025, revalued amounts under IAS 16 (acc-001); USD 719.93m in history.json, entered in thousands.
- `base.ppe_non_depreciable`: reference 411,474.0 | agent 410,300.0
  - source: `derived:land_and_cip_last`
  - rationale: Land plus construction in process at FY2025 (USD 410.30m in history.json): not depreciated (IAS 16, acc-018).
- `base.revenue`: reference 59,497.0 | agent 59,550.0
  - source: `derived:revenue_last`
  - rationale: FY2025 revenue USD 59.55m in history.json, entered in USD thousands. Filing: Ps.1,140.5m (p.F-4) at the Refinitiv average rate (acc-006).
- `forecast.capex.pct`: reference [0.284, 0.035, 0.035, 0.035, 0.035] | agent [0.22, 0.03, 0.03, 0.04, 0.05, 0.06, 0.08, 0.1, 0.11, 0.13]
  - source: `research:fact-014 + accounting:acc-032 + judgment:dcf-analyst`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q6). 2026: completion of the 166 GIC I rooms under the US$15.0m guaranteed-maximum-price contract (fact-014, Feb 2026-Feb 2027) plus small maintenance; the percentage gives 2026 capex of USD 14.7m in run 20261125T230459Z, close to the contract amount. The contract amount includes VAT; that VAT is not in the year-end VAT receivable, so its recovery is not modelled (review rev-015, immaterial). 2027-2029: 3-4% of revenue for building and systems capex on hotels opened in 2023-2024; the FF&E replacement reserve is already expensed in EBITDA (Ps.35.4m in 2025, p.F-4, acc-032). 2030-2035: capex rises for the first renovation of buildings and hard goods (buildings 35-40 years, p.F-23), not for FF&E, which the expensed reserve covers (review rev-013). Capex reaches the D&A level in 2035 (run 20261125T232046Z: capex 15,906 vs D&A 15,461), so the explicit period matches the ronic terminal value (review rev-001). D&A is still rising in 2035, so this is an approximate steady state (rev-014). The low-capex alternative (3% throughout) is OPEN_QUESTIONS Q6 (c). The US$42.7m condo contract (fact-015) is outside scope (OPEN_QUESTIONS Q1).
- `forecast.da.existing_life`: reference 22.83 | agent 30
  - source: `filing:20-F_2025.txt p.F-23 + accounting:acc-001 + judgment:dcf-analyst`
  - rationale: Depreciable PP&E is mostly revalued buildings (USD 288.85m of the depreciable base, acc-001) with a 35-40 year life (p.F-23), opened 2023-2024; FF&E (5 years) and right-of-use assets are small. A 30-year blended remaining life gives economic depreciation of the buildings. Year-1 D&A is below FY2025 (USD 15.06m) because the 2-year OS&E and 5-year FF&E are mostly depreciated (p.102, acc-018). In the terminal value (ronic) D&A acts as the steady-state maintenance reinvestment.
- `forecast.da.new_life`: reference 10 | agent 15
  - source: `judgment:dcf-analyst`
  - rationale: Mix of the 166-room completion (building works, long life) and later maintenance capex (FF&E, 5-10 years).
- `forecast.ebit.margin`: reference [0.08, 0.16, 0.25, 0.3, 0.32] | agent [-0.02, 0.1, 0.18, 0.22, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25]
  - source: `judgment:dcf-analyst + derived:ebitda_margin + research:fact-039 + research:fact-040`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q3). EBITDA margin was -10.7% in 2025 (derived:ebitda_margin) in the first full year of Vivid. 2026 stays near break-even: operator change, opening costs of 166 rooms, restructuring fees (Ps.141.4m of fees in 2025, acc-006). Ramp to a stabilised 25% by 2030, below Playa's company-level adjusted EBITDA margin of 28.5% (fact-040) and its Cancun owned-resort margin of 34.5% (fact-039), because Murano is smaller, has Mexico City business hotels and carries public-company overhead. FF&E replacement reserve is expensed inside EBITDA (p.F-4, acc-032). Debtwire reported very weak operating results at the Cancun assets in October 2025 (fact-053), so 2026 stays negative. FX: the forecast is in USD at the FY2025 translation basis (Refinitiv average rate, accounting/items.yaml header) and assumes no real change in MXN/USD. About half of revenue (Mexico City) and most costs are in MXN, while GIC revenue is in USD (fact-010, fact-011, drv-001), so a stronger peso lowers the margin. This is not modelled separately and is a risk in the report.
- `forecast.nol.opening`: reference 80,294.3 | agent 0
  - source: `accounting:acc-030`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q5). Unrecognised tax losses are Ps.1,904.8m (USD 106.10m, acc-030), but part expires in 2028 and losses held in trusts can be used only by those trusts (p.F-50). It is not known which entities hold them, so the opening balance is set to zero. New forecast losses build a NOL.
- `forecast.nwc.pct`: reference [-0.35, -0.25, -0.18, -0.12, -0.1] | agent [-0.15, -0.15, -0.15, -0.15, -0.15, -0.15, -0.15, -0.15, -0.15, -0.15]
  - source: `judgment:dcf-analyst + derived:delta_nwc`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q4). NWC released cash in every year since 2023 (derived:delta_nwc), but the 2024-2025 releases are inflated by distress (unpaid suppliers and leases, acc-028) and by debt-like items in current liabilities (related-party loans, deferred underwriting fee, acc-024, acc-025). Only advance deposits and payables that grow with revenue are kept: 15% of the revenue increase. The debt-like items are deducted once, in bridge.other_claims, and are not paid through NWC.
- `forecast.revenue.growth`: reference [0.35, 0.25, 0.025, 0.025, 0.025] | agent [0.12, 0.25, 0.1, 0.07, 0.05, 0.045, 0.04, 0.035, 0.03, 0.025]
  - source: `judgment:dcf-analyst + research:fact-004 + research:fact-006 + research:fact-008 + research:fact-038 + research:fact-012 + research:fact-036`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q3). Capacity-led ramp-up. 2026: 166 more GIC I rooms open in Q3 2026 (fact-004) on top of the 400 Vivid rooms, partly offset by the Hyatt-to-Ennismore operator change (fact-012) and weaker Cancun air traffic in 2025 (fact-036). 2027: first full year of 566 rooms (GIC I was Ps.561.5m of Ps.1,140.5m revenue in 2025, fact-010, p.F-4). 2028-2030: occupancy at Vivid (68.7%, fact-006) and Mondrian CDMX (52.5%, fact-009) moves toward the Cancun market level (74%, fact-038); Andaz is already at 76.2% (fact-008). Then a fade to terminal growth.
- `forecast.tax_rate`: reference [0.3, 0.3, 0.3, 0.3, 0.3] | agent [0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3]
  - source: `research:fact-049 + accounting:acc-030`
  - rationale: Mexican statutory income tax rate of 30% (p.F-47); all hotel operations are in Mexico.

**Grade** (better / defensible / weak / wrong): ______  
**Comment:** 

### D2. Timing and dates

Value effect: dEV 5,939.8, dEquity 5,939.8, dPer share 0.07451.

- `meta.horizon_years`: reference 5.0 | agent 10.0
  - source: `setting`
  - rationale: (setting; see the agent's notes)
- `timing.mid_year`: reference 0.0 | agent 1.0
  - source: `setting`
  - rationale: (setting; see the agent's notes)
- `timing.stub`: reference none | agent prorate
  - source: `setting`
  - rationale: (setting; see the agent's notes)

**Grade** (better / defensible / weak / wrong): ______  
**Comment:** 

### D3. WACC

Value effect: dEV 13,942.4, dEquity 13,942.4, dPer share 0.1749.

- `wacc.beta`: reference 1.198 | agent 1.08
  - source: `research:fact-048`
  - rationale: Damodaran January 2026 US Hotel/Gaming levered beta (63 firms) at the industry D/E of 39.75%, which is also the target structure in debt_weight.
- `wacc.cost_of_debt_pretax`: reference 0.1404 | agent 0.13
  - source: `research:fact-019 + accounting:acc-023`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q11). The company is IN DEFAULT (fact-020). Target-structure cost of debt set at the 2031 Notes contractual all-in coupon (11% cash + 2% PIK, fact-019); this is a floor for a distressed issuer (estimate-wacc skill). Bank loans are SOFR+3.5-4.25% and Finamo/Exitus 15% (acc-023).
- `wacc.country_risk`: reference 0.025 | agent 0.0246
  - source: `research:fact-046`
  - rationale: Damodaran January 2026 country risk premium for Mexico (Baa2); all assets and operations are in Mexico and the beta is US-based.
- `wacc.debt_weight`: reference 0.4152 | agent 0.28
  - source: `research:fact-048 + judgment:dcf-analyst`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q11). Target D/(D+E) for a stabilised hotel owner, consistent with the Damodaran Hotel/Gaming D/E of 39.75% (fact-048) used for the levered beta. Not the current structure: the company is in default and book debt exceeds the DCF value of the hotels.
- `wacc.erp`: reference 0.05 | agent 0.0423
  - source: `research:fact-045`
  - rationale: Damodaran implied US equity risk premium at the start of 2026 (published January 2026, before as_of).
- `wacc.risk_free`: reference 0.0452 | agent 0.0418
  - source: `research:fact-044`
  - rationale: 10-year US Treasury par yield on 2025-12-31; the cash flows are in USD.

**Grade** (better / defensible / weak / wrong): ______  
**Comment:** 

### D6. Bridge: non_operating_assets

Value effect: dEV -, dEquity 22,546.7, dPer share 0.2828.

- `bridge.non_operating_assets`: reference 204,913.3 | agent 227,460.0
  - source: `derived:non_operating_assets_last + derived:receivables_tax`
  - rationale: PROVISIONAL (OPEN_QUESTIONS Q1, Q10). Sum of: assets held for sale (land units 3 and 5, USD 125.73m, acc-003) plus Baja investment property (USD 78.59m, acc-031) = USD 204.32m (derived:non_operating_assets_last), at carrying value, neither produces forecast revenue; plus the VAT receivable from GIC construction, USD 23.14m (Ps.416.7m, p.F-3; review rev-004), recoverable from the tax authority and not used by the NWC method. The NAFIN and Finamo debt that the land is meant to settle stays in debt (no netting). The tax on the land transfer is in other_claims; the USD 22.0m deferred tax on the Baja land is not deducted because no sale is planned (p.F-38; OPEN_QUESTIONS Q10).

**Grade** (better / defensible / weak / wrong): ______  
**Comment:** 

### D7. Bridge: debt

Value effect: dEV -, dEquity -22,618.4, dPer share -0.2837.

- `bridge.debt`: reference 597,101.6 | agent 619,720.0
  - source: `accounting:acc-023`
  - rationale: Full creditor claim at 2025-12-31 at Ps.17.9528/USD: gross principal USD 558.55m + accrued unpaid interest USD 51.06m + lease liabilities USD 10.11m (acc-023, acc-028). Book value (not a recovery value) - PROVISIONAL, OPEN_QUESTIONS Q2. Leases are inside this figure, so lease_liabilities is left empty.

**Grade** (better / defensible / weak / wrong): ______  
**Comment:** 

### D8. Bridge: lease_liabilities

Value effect: dEV -, dEquity 10,113.3, dPer share 0.1269.

- `bridge.lease_liabilities`: reference 10,113.3 | agent -
  - source: ``
  - rationale: (not in agent's model)

**Grade** (better / defensible / weak / wrong): ______  
**Comment:** 

### D9. Bridge: other_claims

Value effect: dEV -, dEquity -37,362.9, dPer share -0.4687.

- `bridge.other_claims`: reference 14,477.1 | agent 51,840.0
  - source: `accounting:acc-024 + accounting:acc-025 + accounting:acc-026 + accounting:acc-029 + accounting:acc-003 + filing:20-F_2025.txt p.F-37`
  - rationale: Debt-like claims, sum of: related-party loans USD 11.03m (acc-024), deferred underwriting fee USD 3.00m (acc-025), unpaid Exitus equity kicker USD 3.10m (acc-026), warrants liability USD 0.44m (acc-029), and the deferred tax of USD 34.27m (Ps.615.3m) on the held-for-sale land, which becomes payable when the land is transferred to NAFIN and Finamo (p.F-37, acc-003; review rev-002). PROVISIONAL: consistent with the zero opening NOL (OPEN_QUESTIONS Q5). Key money and condo down payments (acc-027) are not included (OPEN_QUESTIONS Q2).

**Grade** (better / defensible / weak / wrong): ______  
**Comment:** 
