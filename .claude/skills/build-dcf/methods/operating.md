# Revenue and EBIT

## Revenue

| Method | Use when |
|---|---|
| `growth` | default; growth rates per year |
| `explicit` | a reference model or a contract book gives the levels |

- Anchor year 1 to guidance or a research fact; fade to the terminal growth by the
  last year. A gap above 3 pp between the last year and terminal growth triggers
  `growth_gap_to_terminal`: extend the horizon (up to 20 years) instead of jumping.
- Capacity businesses (hotels, airlines, plants): check revenue against capacity
  (rooms x occupancy x rate). Growth above capacity needs capex.
- In ramp-up (see `diagnostics.ramp_up_years`), history ratios are not a guide.

## EBIT

| Method | Use when |
|---|---|
| `margin` | EBIT margin is the natural driver; D&A is small or stable |
| `ebitda_margin` | D&A is modelled from PP&E (`da.ppe_rollforward`) or is large; EBIT = EBITDA - D&A |

- Use `ebitda_margin` whenever D&A comes from `ppe_rollforward`. With `margin`,
  a change in D&A would wrongly change FCFF one for one.
- Normalise history first: remove one-off items listed as `recurring: false` in
  `accounting/items.yaml`; keep recurring ones (restructuring every year, SBC).
- A margin above the best steady historical year triggers `margin_above_history`.
  Support it with a research fact (pricing, mix, scale) or ask the user.
