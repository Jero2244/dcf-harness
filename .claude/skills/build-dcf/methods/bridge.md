# Enterprise value to equity value

equity = EV + cash + non_operating_assets - debt - lease_liabilities - minorities - other_claims

Take every item from the balance sheet at the valuation date, in the model's
units and currency, with the FX rate stated in the rationale.

- `cash`: include restricted cash only if it can reach equity holders; say so.
  The validator warns if history shows cash and the bridge has none.
- `non_operating_assets`: assets held for sale, investment property, equity
  stakes, excess land. Exclude them from the operating forecast (no FCF from them).
- `debt`: book value including accrued interest, unless a dated market price
  (bond quote) is sourced. In default, debt is often worth less than book; that
  is a judgment for the user: raise it in OPEN_QUESTIONS.md with both values.
- `lease_liabilities`: only if lease costs are excluded from EBIT (IFRS 16
  depreciation + interest). If EBIT already bears the full rent, leave out.
- `other_claims`: related-party payables, deferred fees, warrants carried as
  liabilities, pensions, provisions that are debt-like.
- `shares_diluted`: shares at the valuation date plus in-the-money options and
  convertibles (treasury method). Warrants carried as a liability are already
  in `other_claims`; do not count them twice.
- Do not deduct deferred tax liabilities from a revaluation surplus as debt.
