# Tax

- `forecast.tax_rate`: the operating cash tax rate on EBIT, per year. Use the
  statutory rate unless a filing or accounting item supports another (incentives,
  regimes). A terminal rate more than 5 pp below `wacc.tax_rate_marginal` warns.
- `forecast.losses`:
  - `no_shield`: tax 0 on losses, nothing carried. Conservative default.
  - `immediate_credit`: losses offset other group profits in the same year.
    Rarely right for a standalone valuation.
  - `carryforward`: needs `forecast.nol.opening` from the tax note (unused tax
    losses, gross amount). Set `usage_limit` (US federal: 0.8; Mexico: 1.0).
- Check expiry: drop vintages that expire before EBIT turns positive (the tax
  note lists losses by year of expiry). Check ring-fencing: losses in trusts or
  subsidiaries may only offset their own profits.
- The model uses normal tax for the terminal value and values a NOL left after
  the horizon separately (`terminal.pv_nol`).
- Effective tax rates in history are often meaningless (deferred tax swings,
  valuation allowances): see the `tax_*` anomaly flags and accounting items.
