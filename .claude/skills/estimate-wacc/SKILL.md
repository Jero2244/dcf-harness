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
| `beta` | unlevered peer median, relevered at the target D/E | state the peer set; same debt definition in relevering and in weights |
| `country_risk` | sovereign spread (EMBI) or rating-based default spread, x equity/bond volatility if used | do not add it if the beta comes from local-market regressions |
| `cost_of_debt_pretax` | yield on traded debt, or rating/coverage-based spread over rf | contractual rate is a floor, not an estimate, for a distressed company |
| `tax_rate_marginal` | statutory rate | the shield has value only if the company pays tax: with NOLs it is overstated |
| `debt_weight` | target D/(D+E): peer median or management target | market weights for a stable structure |

## Red flags (the reviewer checks these)

- Beta relevered with net debt while weights use gross debt (rareliquid part 3).
- Debt priced at a discount in the bridge but the contractual rate in kd (MRNO v3).
- WACC from a named range or link to another workbook (rareliquid part 1: a
  Chipotle model's WACC).
- Company in default: say so in the rationale of `cost_of_debt_pretax` and
  `debt_weight`; the reviewer will challenge both.
