# Murano Global Investments PLC (MRNO) - DCF valuation

Run `20261125T233239Z`. The valuation date is the end of fiscal 2025 and the data cut-off is in June 2026
(no data published later is used). Currency USD, amounts in thousands.

**Status: PROVISIONAL.** The user was not available. Every judgment call has a provisional base
choice, and `OPEN_QUESTIONS.md` lists the options with their value impact from runs.

## Thesis

- On a going-concern FCFF basis, the operating hotels are worth much less than the creditor claims.
- The DCF gives an enterprise value of **101,065** and an equity value of
  **-327,835**, which is **USD -4.1124 per share**.
- Equity is negative. A negative DCF equity value means that ordinary shares have no claim on the
  operating value in a going concern. Any value for the shares depends on the restructuring terms, on
  option value, or on asset values above the DCF.
- The result is robust in sign. Equity stays negative in every single-change sensitivity in
  `OPEN_QUESTIONS.md`. Only the combined upside case, with every favourable option together, is slightly
  positive.

## Value bridge

| Item | Value |
|---|---|
| PV of explicit FCFF (2026-2035) | 61,966 |
| PV of terminal value | 39,099 |
| Enterprise value | 101,065 |
| Plus cash (including restricted cash) | 15,200 |
| Plus non-operating assets (held-for-sale land, Baja investment property, construction VAT receivable) | 227,460 |
| Minus debt (principal, accrued unpaid interest, leases) | 619,720 |
| Minus other claims (related-party loans, deferred fees, Exitus kicker, warrants, tax on the land transfer) | 51,840 |
| **Equity value** | **-327,835** |
| Shares at the valuation date (thousands) | 79,719 |
| **Value per share (USD)** | **-4.1124** |

The terminal value is 38.7% of enterprise value. The implied terminal multiple is
3.5x EBITDA.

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
| 2026 | 66,696 | -12,144 | 10,810 | 14,673 | -14,935 |
| 2027 | 83,370 | -3,046 | 11,383 | 2,501 | 8,337 |
| 2028 | 91,707 | 4,950 | 11,558 | 2,751 | 15,007 |
| 2030 | 103,033 | 13,675 | 12,083 | 5,152 | 17,370 |
| 2035 | 122,356 | 15,128 | 15,461 | 15,906 | 10,592 |

- **Revenue.** Growth comes from capacity: the added GIC I rooms open in Q3 2026 and then occupancy at
  Vivid and Mondrian Mexico City moves toward the Cancun market level, and growth fades to inflation.
- **EBITDA margin.** The margin stays negative in 2026 because of the operator change, opening costs and
  restructuring fees. It reaches a stabilised level in 2030 that is below the Playa peer margins.
- **Capex.** 2026 carries the guaranteed-maximum-price contract for the added rooms. Capex then rises
  from a low level to the D&A level by the final year. The final year is an approximate steady state,
  because D&A is still rising.
- **WACC** is 10.62%. The cost of equity is 11.21%: US risk-free
  rate, Damodaran US hotel beta and ERP, plus the Mexico country risk premium. The after-tax cost of
  debt is 9.10% at a target debt weight of 28.0%.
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
  101,065. The appraiser uses a lower discount rate on stabilised occupancy (p.F-36)
  and does not deduct the distress or the maintenance capex modelled here.
- **Market.** The share price at the valuation date was positive but small. The free float is thin, and
  the main shareholder owns most of the shares. The positive price is consistent with option value on a
  restructuring, and not with a positive going-concern DCF value.

## Sources

The annual 20-F report for fiscal 2025 in `raw/`; the Refinitiv export (`history.json`);
`accounting/items.yaml`; `research/dossier.yaml`; review rounds in `runs/`.
