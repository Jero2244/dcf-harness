# Net working capital

Sign convention: `delta_nwc > 0` means NWC went up, a cash OUTFLOW. The cash flow
statement uses the opposite sign. Convert before input. (AMZN reference models
got this wrong: value overstated by about 48%.)

| Method | Use when | Diagnostics |
|---|---|---|
| `level_pct_revenue` | default; NWC level as % of revenue, delta from `base.nwc` | `nwc_pct_revenue_last`, `nwc_pct_rev_cv` |
| `change_pct_revenue_change` | NWC need tied to growth only | stable delta / delta revenue |
| `change_pct_revenue` | to reproduce banker models; drifts when growth changes | - |
| `none` | only if `delta_nwc_abs_pct_revenue_avg` < 1% (error otherwise) | - |

- `base.nwc` = operating NWC at the last FYE (`derived:nwc_operating`): excludes
  cash, debt, current portion of debt, accrued interest and assets held for sale.
- Inventory-heavy (`inventory_share_of_nwc_assets` > 0.6) with unstable DIO:
  model the level from days (convert days to % of revenue in the rationale).
- Negative NWC (airlines, subscriptions, hotels with advances): the release of
  cash grows with revenue. Do not let it fund the terminal value forever.
- Distress: unpaid payables and interest make NWC look very negative. Expect it
  to normalise after a restructuring (a cash outflow). How far and how fast is a
  judgment: raise it with the user, with the value impact of the options.
- `nwc_direction_vs_history` warns when the forecast reverses the historical
  direction. Explain the reason or recheck the sign.
