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
        levered_beta: <number>      # regression stated in the source (period, frequency, index)
        debt_to_equity: <number>    # market D/E, gross debt (same definition as debt_weight)
        tax_rate: <decimal>         # peer's marginal rate
        source: "research:fact-NNN"
        rationale: "<what makes it comparable>"
      # ... at least 3 peers
```

- **Peers are named companies** comparable in business and geography: what they
  own, where, and who their guests are. A published industry beta (e.g. a
  Damodaran US industry average) is not a peer set: it mixes in unrelated
  businesses (casinos, cruise lines) and another country's market. Use it only
  as a cross-check in the rationale.
- At least 3 peers. Say in the beta `rationale` why these and not others.
- Each peer's beta, D/E and tax rate come from a dated source at or before `as_of`.
- The research agent collects these facts; ask for them if the dossier lacks them.

Validator warnings (each needs an override with evidence, or a fix):
`beta_not_from_peers` (a typed beta), `beta_peer_set_small` (< 3 peers),
`beta_peer_is_aggregate` (a peer named like an industry, index or average).

## Red flags (the reviewer checks these)

- A US industry beta for a non-US company, or an industry average presented as a peer.

- Beta relevered with net debt while weights use gross debt (rareliquid part 3).
- Debt priced at a discount in the bridge but the contractual rate in kd.
- WACC from a named range or link to another workbook (rareliquid part 1: a
  Chipotle model's WACC).
- Company in default: say so in the rationale of `cost_of_debt_pretax` and
  `debt_weight`; the reviewer will challenge both.
