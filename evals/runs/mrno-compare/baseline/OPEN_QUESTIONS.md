# Open questions for the owner (MRNO DCF, valuation date 2025-12-31)

All amounts are in USD thousands. "Δ/share" is the change in value per share against the base case (−2.29 USD).
`python scenarios.py` reproduces every figure. Each base case below is **PROVISIONAL**. You must confirm or change it.

| # | Question | Options | Δ per share | Provisional base |
|---|----------|---------|-------------|------------------|
| 0 | How do we show a negative equity result? | (a) Report the arithmetic result (−182,817; −2.29/share). (b) Floor it at 0. (c) Use 0 plus the option value of limited liability. Market evidence: SEPA share sales at about 1.99/share in Jan-2026 (20-F). | (a) −2.29, (b) 0.00, (c) > 0 | **(a) PROVISIONAL**. results.yaml shows the arithmetic value. The report says that the economic value of the shares is about zero plus option value. |
| 1 | What is the cost of debt, target leverage and distress premium? | Kd 11% (2031 Notes coupon) or 9% (normal BB); D/C 45% or 60%; extra 3% on Ke | Kd 9%: +0.16. D/C 60%: 0.00. +3% Ke: −0.31 | **Kd 11%, D/C 45%, no premium (WACC 10.34%) PROVISIONAL** |
| 1b | Which ERP convention do we use? | 4.23% mature-market ERP (Damodaran Aaa, 5-Jan-2026) + Mexico CRP 2.46%, or the US ERP of 4.46% | −0.04 | **4.23% + 2.46% PROVISIONAL** |
| 2 | What is the Cancun GIC I operating case after the move from Hyatt to Ennismore (Mondrian, 566 keys)? | Base: rev/key 1.23x 2025 by 2030, 25% margin. Upside: 1.40x and 30%. Downside: 1.0x and 20%. | Upside +0.49. Downside −0.49 | **Base PROVISIONAL**. No KPI data (occupancy/ADR) or business plan is disclosed. CBRE values the hotel at 326,400. This value needs much higher EBITDA than the 2025 actuals support. |
| 3 | What is the terminal growth rate (USD nominal)? | 2% / 3% / 4% | −0.11 / 0 / +0.15 | **3% PROVISIONAL** |
| 4 | Do we apply haircuts to non-operating land and condos? | (a) None: Bajamar at book, other land at book residual, condos = CBRE 134.3m − GMP 36.8m. (b) Base: 30% on land, 20% on condos. (c) 50% / 40% | (a) +0.99. (c) −0.74 | **(b) PROVISIONAL**. These are Level-3 appraisals. The 2025 revaluation was −Ps3.8bn. The company is in default, so a forced sale is possible. |
| 4b | Is the CBRE residential value (134.3m) "as-is" or "as-complete"? | If as-is, do not deduct the GMP (36.8m ex-VAT) | +0.37 if as-is | **As-complete; deduct the GMP. PROVISIONAL** |
| 4c | Is tax due on disposal of revalued land (DTL about Ps615m = 34,300 on units 3 and 5)? | Deduct or ignore | −0.43 if deducted | **Ignore PROVISIONAL**. The land goes to creditors as payment in kind. Tax losses may absorb the gain. |
| 5 | Are the trade payables above 10% of revenue (31,600; construction and overdue suppliers) a debt-like claim? | Claim or ordinary NWC | Not a claim: +0.40 | **Claim PROVISIONAL** |
| 6 | Is the VAT receivable (23,200, from construction) recoverable? | Include at face or exclude | Exclude: −0.29 | **Include at face PROVISIONAL** |
| 7 | Do we take debt at claim value or at carrying value? | Face + accrued interest (620,600) or carrying value | Carrying: +0.16 | **Face PROVISIONAL**. The term sheet exchanges the Notes dollar-for-dollar. It has no haircut. |
| 8 | What is the corporate cost run-rate after the restructuring? | 6.0m in 2026, then 4.5m (+3%/yr), or 3.0m | 3.0m: +0.20 | **4.5m PROVISIONAL** |
| 9 | Which share count do we use? | 79,718.832k (20-F at 31-Dec-2025) or 82,082k (Refinitiv / report date; includes SEPA shares issued in Jan–Feb 2026) | Small effect (equity is negative) | **79,718.832k PROVISIONAL**. The post-YE shares were issued for cash that is not in the YE balance sheet. |
| 11 | How much of the NOL pool can we use (Ps1,905m = 106,100)? | Full pool or trust-level restriction (note 13) | 0 (cash tax is 0 in all explicit years in both cases) | **Full pool PROVISIONAL** |
| 12 | What is the terminal D&A? | D&A = capex (3.1m; the buildings are fully depreciated over time) or keep 15.8m (tax shield on a historical-cost tax base of about Ps7.0bn) | +0.25 if kept | **D&A = capex PROVISIONAL**. This is a conservative steady state. |
| 13 | Is the unamortised key money (Ps81.9m = 4,560; note 3(r)) a claim? | It is repayable if an HMA ends. The Hyatt GIC I HMA is to end. | Not a claim: +0.06 | **Claim PROVISIONAL**. The 20-F does not give the split between Hyatt and Accor. |
| 14 | How do we derive "GIC II and other land"? | Residual = PP&E (713.7m) − Insurgentes 92.3m − GIC I hotel 326.4m − condos 134.3m − FF&E 13.3m − beach club about 29m (cost). The 20-F gives no value per unit. Options: base residual (118.3m before haircut); 0 (the residual is already inside the hotel appraisals); or include the beach club and FF&E | Zero: −1.04. Wider: +0.37 | **Base residual PROVISIONAL**. This assumes that the balance sheet carries the hotels and condos at the Item-4 appraisal values. |

Resolved, no decision needed: restricted cash at 31-Dec-2025 was only Ps0.1m (note 5), so all cash is available. Customer advances split into guest deferred revenue (Ps89.7m, NWC) and condo down payments (Ps105.4m, a claim against the condo value) (note 15).

## Cross-check that matters for questions 2 and 14
Suppose you value the hotels at their appraisal values (Insurgentes 92,300 + GIC I hotel 326,400) and keep all other items the same. Equity is then +118,700 (**+1.49/share**). The sign of the equity value depends on whether you accept the Cancun appraisal or the cash-flow forecast.
