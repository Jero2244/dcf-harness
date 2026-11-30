---
name: estimate-wacc
description: How to set the WACC inputs in assumptions.yaml (risk-free rate, ERP, beta, country risk, cost of debt, tax shield, weights) consistently with the cash flow currency. Use when drafting or reviewing the wacc section.
---

# Estimate the WACC

The model computes WACC = (1 - wd) x (rf + beta x ERP + CRP) + wd x kd x (1 - t).
You set the components; never type a WACC. `discount_rate_override` exists only
to reproduce reference models and always warns.

## Consistency first

- Currency: rf, ERP and kd in the currency of the cash flows. USD cash flows →
  US Treasury yield at `as_of`. A nominal local-currency model needs a local
  nominal rf, or a USD rate plus the inflation differential.
- Basis: nominal cash flows with a nominal rate; real with real.
- Dates: every market input dated at or before `as_of`.

## Components

| Input | Source | Notes |
|---|---|---|
| `risk_free` | 10Y government yield at `as_of` (`fred-macro` skill for UST) | match the duration of the cash flows |
| `erp` | a dated survey or implied ERP (e.g. Damodaran, month stated) | one ERP across all valuations at the same date |
| `beta` | `method: relevered_peers` (see below) | the model unlevers each peer, takes the median, relevers at `debt_weight` |
| `country_risk` | sovereign spread (EMBI) or rating-based default spread, x equity/bond volatility if used | do not add it if the beta comes from local-market regressions |
| `cost_of_debt_pretax` | yield on traded debt, or rating/coverage-based spread over rf | contractual rate is a floor, not an estimate, for a distressed company |
| `tax_rate_marginal` | statutory rate | the shield has value only if the company pays tax: with NOLs it is overstated |
| `debt_weight` | target D/(D+E): peer median or management target | market weights for a stable structure |

## Beta from comparable peers

Never type a levered beta. List the peers; the model unlevers each one (Hamada,
with the peer's own D/E and tax rate), takes the median, and relevers it at
`wacc.debt_weight` with `wacc.tax_rate_marginal`. The beta then moves with the
target structure: a run with another `debt_weight` gets its own beta.

```yaml
wacc:
  beta:
    method: relevered_peers
    rationale: "<why this peer set: business, geography, what was excluded and why>"
    peers:
      - name: <peer company name>
        ticker: <TICKER>
        levered_beta: <number>      # copied from betas.json peers.<TICKER>.beta (src.beta)
        debt_to_equity: <number>    # market D/E, gross debt (same definition as debt_weight)
        tax_rate: <decimal>         # peer's marginal rate
        source: "research:fact-NNN"   # for D/E and tax; the beta is checked against betas.json by ticker
        rationale: "<what makes it comparable>"
      # ... at least 3 peers
```

- **Peers are named companies** comparable in business and geography: what they
  own, where, and who their guests are. A published industry beta (e.g. a
  Damodaran US industry average) is not a peer set: it mixes in unrelated
  businesses (casinos, cruise lines) and another country's market. Use it only
  as a cross-check in the rationale.
- At least 3 peers. Say in the beta `rationale` why these and not others.
- Each peer's D/E and tax rate come from a dated source at or before `as_of`.
- The research agent collects these facts; ask for them if the dossier lacks them.

### Measure the peer betas (`src.beta`)

Published betas use different windows and frequencies (2y weekly, 5y monthly,
daily), so a median of them mixes incompatible numbers. Measure every peer the
same way from a price export in `raw/`:

```
python -m src.beta raw/<prices>.xlsx --as-of <as_of>     --pair <PEER1>=<BENCH1> --pair <PEER2>=<BENCH2> ... --out companies/<T>/betas.json
```

- Fixed for every peer: 2 years of weekly returns (Friday closes) ending at `as_of`.
- Chosen per peer: the benchmark. Use the index where the peer trades (its home
  market index), or a regional/global index if that is where it is priced.
  State each peer's benchmark and why in the peer `rationale`.
- The price file is a table with a `Date` header row and one column per peer
  and benchmark. Use total return or adjusted prices if available. If `raw/`
  has none, ask the user to export one.
- Copy each `beta` into `levered_beta` (2 decimals or more). A typed beta that
  differs from betas.json is an error (`beta_peer_mismatch`).
- Read `se`: a peer whose beta has a standard error above about 0.3 adds noise
  to the median. `thin_trading`, `low_r2` and `short_history` flags become
  warnings: drop the peer, or justify keeping it.

Validator warnings (each needs an override with evidence, or a fix):
`beta_not_from_peers` (a typed beta), `beta_peer_set_small` (< 3 peers),
`beta_peer_is_aggregate` (a peer named like an industry, index or average),
`beta_not_measured` (no betas.json), `beta_peer_not_measured` (ticker missing
from betas.json), `beta_as_of_mismatch`, `beta_peer_thin_trading`,
`beta_peer_low_r2`, `beta_peer_short_history`.
Errors: `beta_peer_mismatch` (typed beta differs from betas.json),
`beta_after_as_of` (prices measured past `as_of`).

## Red flags (the reviewer checks these)

- A US industry beta for a non-US company, or an industry average presented as a peer.

- Beta relevered with net debt while weights use gross debt (rareliquid part 3).
- Debt priced at a discount in the bridge but the contractual rate in kd.
- WACC from a named range or link to another workbook (rareliquid part 1: a
  Chipotle model's WACC).
- Company in default: say so in the rationale of `cost_of_debt_pretax` and
  `debt_weight`; the reviewer will challenge both.
