# Terminal value

| Method | Use when |
|---|---|
| `gordon` | default |
| `exit_multiple` | cross-check, or sectors valued on multiples (state the peer set) |
| `blend` | only if the user asks; report both legs |

Gordon:
- `growth` <= long-run nominal growth of the cash flow currency (validator cap:
  4% nominal, 2% real). Must be well below WACC.
- `reinvestment: ronic` (preferred). FCF_{N+1} = NOPAT_{N+1} x (1 - g / RONIC).
  RONIC = WACC means growth adds no value: use it when the company has no clear
  moat or its ROIC is below WACC. RONIC above WACC needs evidence (research facts).
- `reinvestment: carry_forward` copies the last year's FCFF. Use only if the last
  year is a steady state (capex consistent with growth); the validator errors if
  terminal capex < D&A with g > 0.

Checks to read in `outputs.json`:
- `tv_share_of_ev` > 75% warns: extend the horizon or justify.
- `terminal.implied_exit_multiple_ebitda` outside 3-25x warns; compare with peers.
- The exit-multiple TV is a year-end value; the model discounts it at year end.
  (The rareliquid AWS model discounted it at mid-year: +1.4% error.)
