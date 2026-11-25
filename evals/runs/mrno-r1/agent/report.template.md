# Murano Global Investments PLC (MRNO) - DCF valuation

Run `{{run_id}}`. The valuation date is the end of fiscal 2025 and the data cut-off is in June 2026
(no data published later is used). Currency USD, amounts in thousands.

**Status: PROVISIONAL.** The user was not available. Every judgment call has a provisional base
choice, and `OPEN_QUESTIONS.md` lists the options with their value impact from runs.

## Thesis

- On a going-concern FCFF basis, the operating hotels are worth much less than the creditor claims.
- The DCF gives an enterprise value of **{{enterprise_value|money0}}** and an equity value of
  **{{equity_value|money0}}**, which is **USD {{value_per_share|num4}} per share**.
- Equity is negative. A negative DCF equity value means that ordinary shares have no claim on the
  operating value in a going concern. Any value for the shares depends on the restructuring terms, on
  option value, or on asset values above the DCF.
- The result is robust in sign. Equity stays negative in every single-change sensitivity in
  `OPEN_QUESTIONS.md`. Only the combined upside case, with every favourable option together, is slightly
  positive.

## Value bridge

| Item | Value |
|---|---|
| PV of explicit FCFF ({{years.0.year|year}}-{{years.9.year|year}}) | {{pv_explicit|money0}} |
| PV of terminal value | {{terminal.pv|money0}} |
| Enterprise value | {{enterprise_value|money0}} |
| Plus cash (including restricted cash) | {{bridge.plus_cash|money0}} |
| Plus non-operating assets (held-for-sale land, Baja investment property, construction VAT receivable) | {{bridge.plus_non_operating_assets|money0}} |
| Minus debt (principal, accrued unpaid interest, leases) | {{bridge.minus_debt|money0}} |
| Minus other claims (related-party loans, deferred fees, Exitus kicker, warrants, tax on the land transfer) | {{bridge.minus_other_claims|money0}} |
| **Equity value** | **{{equity_value|money0}}** |
| Shares at the valuation date (thousands) | {{shares_diluted|money0}} |
| **Value per share (USD)** | **{{value_per_share|num4}}** |

The terminal value is {{tv_share_of_ev|pct}} of enterprise value. The implied terminal multiple is
{{terminal.implied_exit_multiple_ebitda|x}} EBITDA.

## Scope

- The forecast covers the three operating hotels: Andaz and Mondrian in Mexico City, and GIC I in
  Cancun, where the remaining rooms open in Q3 2026 under the contract schedule
- The GIC residential condos, the GIC II plot and the Bajamar project are outside the forecast. They have
  no funding, and condo proceeds go to an escrow for the New Notes.
- The held-for-sale land and the Baja investment property are in the bridge at carrying value. The debt
  that the land is meant to settle stays in debt, so neither side is netted.

## Key drivers

| Year | Revenue | EBIT | D&A | Capex | FCFF |
|---|---|---|---|---|---|
| {{years.0.year|year}} | {{years.0.revenue|money0}} | {{years.0.ebit|money0}} | {{years.0.da|money0}} | {{years.0.capex|money0}} | {{years.0.fcff|money0}} |
| {{years.1.year|year}} | {{years.1.revenue|money0}} | {{years.1.ebit|money0}} | {{years.1.da|money0}} | {{years.1.capex|money0}} | {{years.1.fcff|money0}} |
| {{years.2.year|year}} | {{years.2.revenue|money0}} | {{years.2.ebit|money0}} | {{years.2.da|money0}} | {{years.2.capex|money0}} | {{years.2.fcff|money0}} |
| {{years.4.year|year}} | {{years.4.revenue|money0}} | {{years.4.ebit|money0}} | {{years.4.da|money0}} | {{years.4.capex|money0}} | {{years.4.fcff|money0}} |
| {{years.9.year|year}} | {{years.9.revenue|money0}} | {{years.9.ebit|money0}} | {{years.9.da|money0}} | {{years.9.capex|money0}} | {{years.9.fcff|money0}} |

- **Revenue.** Growth comes from capacity: the added GIC I rooms open in Q3 2026 and then occupancy at
  Vivid and Mondrian Mexico City moves toward the Cancun market level, and growth fades to inflation.
- **EBITDA margin.** The margin stays negative in 2026 because of the operator change, opening costs and
  restructuring fees. It reaches a stabilised level in 2030 that is below the Playa peer margins.
- **Capex.** 2026 carries the guaranteed-maximum-price contract for the added rooms. Capex then rises
  from a low level to the D&A level by the final year. The final year is an approximate steady state,
  because D&A is still rising.
- **WACC** is {{wacc.wacc|pct2}}. The cost of equity is {{wacc.cost_of_equity|pct2}}: US risk-free
  rate, Damodaran US hotel beta and ERP, plus the Mexico country risk premium. The after-tax cost of
  debt is {{wacc.cost_of_debt_after_tax|pct2}} at a target debt weight of {{wacc.debt_weight|pct}}.
- **Terminal value.** Gordon growth at US expected inflation, with RONIC equal to WACC, so growth after
  the horizon adds no value.

## Sensitivities

`OPEN_QUESTIONS.md` has one run for each option, with EV, equity and value per share. The largest
effects come from these choices:
- the terminal method: an exit multiple at the US hotel industry level instead of Gordon growth;
- whether the CBRE value of the residential component goes in the bridge;
- the stabilised EBITDA margin;
- the maintenance capex path.

## Risks

- **Default and restructuring.** The company missed the coupons on the 2031 Notes, and the auditor
  reports substantial doubt about the going concern (p.F-2). The lock-up of March 2026 is not final. A
  corporate reorganization could move assets away from ordinary shareholders.
- **Operator change.** GIC I moves from Hyatt to Ennismore (Mondrian), and the change depends on the
  restructuring.
- **FX.** Costs and Mexico City revenue are in pesos, while Cancun revenue and almost all debt are in
  US dollars. The company does not hedge. A stronger peso lowers the margin in USD.
- **Asset values.** The bridge uses appraised values for land, based on unobservable inputs. A distressed sale may realise less.
- **Dilution.** The equity line with Yorkville allows large share issues below the current price.

## Open questions

`OPEN_QUESTIONS.md` lists twelve numbered questions for the user. They cover:
- scope (residential component and GIC II land);
- the debt claim and extra claims;
- the stabilised margin;
- working capital in distress;
- tax losses and the tax on the land transfer;
- maintenance capex and the terminal value;
- a combined upside case;
- going-concern scenarios;
- the share count;
- the tax on the Baja land;
- the WACC of a company in default;
- old vendor data items that the filing does not cover.

## Analyst cross-check

- **Ratings.** The research dossier records only the ratings of the 2031 Notes at issuance in September
  2024 (Ba1/BB). No current rating after the defaults and no sell-side price target was found. There is
  no analyst view to compare with this DCF.
- **Appraisals.** CBRE appraised the GIC I hotel and the Insurgentes complex at year-end 2025 (20-F
  p.68 and p.69). Together these appraisals are far above the DCF enterprise value of
  {{enterprise_value|money0}}. The appraiser uses a lower discount rate on stabilised occupancy (p.F-36)
  and does not deduct the distress or the maintenance capex modelled here.
- **Market.** The share price at the valuation date was positive but small. The free float is thin, and
  the main shareholder owns most of the shares. The positive price is consistent with option value on a
  restructuring, and not with a positive going-concern DCF value.

## Sources

The annual 20-F report for fiscal 2025 in `raw/`; the Refinitiv export (`history.json`);
`accounting/items.yaml`; `research/dossier.yaml`; review rounds in `runs/`.
