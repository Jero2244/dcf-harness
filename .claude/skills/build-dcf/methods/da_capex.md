# D&A and capex

## D&A

| Method | Use when | Diagnostics |
|---|---|---|
| `pct_revenue` | asset-light, stable D&A/revenue | `da_pct_revenue_3y_avg` |
| `pct_capex` | steady reinvestment, D&A tracks capex | `capex_to_da_3y_avg` near 1 |
| `ppe_rollforward` | asset-heavy (hotels, telecom, utilities, airlines), large PP&E, big capex steps | `ppe_net_last`, `land_and_cip_last`, `ppe_age_last` |

`ppe_rollforward` inputs:
- `base.ppe_net`: net PP&E at the last FYE, from the balance sheet (the validator
  checks it against `history.json`, 5% tolerance). Exclude right-of-use assets
  if leases are handled in the bridge.
- `base.ppe_non_depreciable`: land + construction in progress (the PP&E note).
- `existing_life`: depreciable PP&E / last-year depreciation gives the blended
  remaining life. Check it against the useful-life table in the policies note.
- `new_life`: life of what the forecast capex buys (maintenance FF&E: 5-10 y;
  buildings: 30-50 y). Blend if expansion and maintenance mix.
- Revaluation model (IAS 16): D&A is on revalued amounts; use the revalued net book value.

Never grow D&A by the D&A/PP&E ratio. The validator warns on `da_rate_drift`.

## Capex

- Split maintenance (% of revenue, or FF&E reserve 3-5% of hotel revenue) and
  expansion (project amounts with timing from the filing or research).
- History may have no capex line (Refinitiv export without cash flow):
  `capex_proxy` = change in net PP&E + D&A. It is wrong in years with
  revaluations, impairments or held-for-sale reclassifications (see the flags).
- Terminal year: with growth > 0, capex below D&A is an error under
  `reinvestment: carry_forward`. Prefer `reinvestment: ronic` (terminal card).
