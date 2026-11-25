# MRNO - open questions for the user

Valuation date 2025-12-31, as_of 2026-06-21, USD thousands. All values come from runs in
`companies/MRNO/runs/`. Each sensitivity changes one input from the provisional base and is then
reverted. Q7 is the exception, because it combines several changes. These are round-2 numbers, after the
review round 1 fixes: capex rises to the D&A level by 2035, the land-transfer tax is deducted, and the
VAT receivable is in the bridge.

**Provisional base** (run `20261125T232123Z`; the final run `20261125T233239Z` has the same numbers and
only adds rationale text):
EV 101,065 | equity -327,835 | value per share USD -4.11 | WACC 10.62%.

Equity is negative in every single-change run. Only the combined upside case (Q7) is slightly positive.

| Run | Change from base | EV | Equity | Per share |
|---|---|---|---|---|
| 20261125T232123Z | provisional base | 101,065 | -327,835 | -4.11 |
| 20261125T232228Z | Q1 (b): add CBRE residential component US$134.3m | 101,065 | -193,535 | -2.43 |
| 20261125T232234Z | Q2 (b): debt at book net of issue costs (history) | 101,065 | -313,585 | -3.93 |
| 20261125T232131Z | Q3 (b): stabilised EBITDA margin 20% (fails: implied multiple 2.6x) | 68,706 | -360,194 | -4.52 |
| 20261125T232135Z | Q3 (c): stabilised EBITDA margin 30% | 133,258 | -295,642 | -3.71 |
| 20261125T232143Z | Q4 (b): hold the 2025 NWC ratio (-46.85% of revenue) | 115,264 | -313,636 | -3.93 |
| 20261125T232148Z | Q4 (c): normalise NWC to -15% of revenue by 2029 (fails: NWC direction) | 85,926 | -342,974 | -4.30 |
| 20261125T232154Z | Q5 (b): opening NOL US$106.1m | 116,070 | -312,830 | -3.92 |
| 20261125T233217Z | Q5 (c): no tax on the land transfer | 101,065 | -293,565 | -3.68 |
| 20261125T232208Z | Q6 (b): exit multiple 14.93x EBITDA | 228,447 | -200,453 | -2.51 |
| 20261125T232200Z | Q6 (c): capex 3% of revenue from 2027 (old base) | 125,700 | -303,200 | -3.80 |
| 20261125T232217Z | Q7: Q1b + Q2b + Q3c + Q5b + Q6b together | 295,241 | 14,891 | 0.19 |
| 20261125T233210Z | Q9 (b): report-date shares 82,082,332 plus SEPA cash of US$4.4m | 101,065 | -323,435 | -3.94 |
| 20261125T232239Z | Q10 (b): also deduct US$22.0m tax on Baja land | 101,065 | -349,835 | -4.39 |
| 20261125T232252Z | Q11 (b): discount at the cost of equity (debt weight 0) | 94,782 | -334,118 | -4.19 |

"Fails" means that the run has an unjustified validator warning. Its values are still valid for comparison.

1. **Scope: what does the DCF include?** The base values the three operating hotels, including the
   166 GIC I rooms due in Q3 2026. The GIC residential condos, the GIC II plot and Bajamar are outside the
   forecast. The bridge holds the held-for-sale land, the Baja investment property and the construction
   VAT receivable, at carrying value.
   - (a) Base: exclude the residential component and GIC II land.
   - (b) Add the CBRE residential value of US$134.3m (20-F p.69, fact-016): equity -193,535
     (USD -2.43 per share). The value needs the US$42.7m condo contract (fact-015), and condo proceeds
     go to an escrow for the New Notes (fact-023).
   - (c) Model the condo project as its own cash flows. This needs a sales and cost schedule that the
     filing does not give.
   - The filing gives no USD split of land between the operating hotels and the GIC II plot (note 7).
     Can you supply the appraisal by property?

2. **Debt: which claim goes in the bridge?** The base uses the full claim of US$619.7m: gross principal +
   accrued unpaid interest + leases (acc-023). The term sheet of 2026-03-10 keeps principal
   dollar-for-dollar (fact-022), so no haircut is applied.
   - (a) Base: full claim of US$619.7m.
   - (b) Book debt net of issue costs, US$605.5m: equity -313,585 (USD -3.93 per share).
   - (c) A market or recovery value. No dated bond quote before as_of was found, so this option has no
     run. Equity moves one-for-one with the debt value.
   - The base keeps the held-for-sale land and the NAFIN and Finamo debt gross (review rev-008). If the
     transfer settles more debt than the land value, equity is higher by the difference.
   - Should key money (US$4.56m) and condo down payments (US$5.87m) (acc-027) be added as claims? Each
     reduces equity one-for-one. Both are excluded in the base.

3. **Stabilised EBITDA margin and ramp-up.** The base ramps from -2% (2026) to 25% (2030 onward).
   Peers: Playa company level 28.5% (fact-040), Playa Cancun owned resorts 34.5% (fact-039). Weak Cancun
   results in 2025 (fact-053). There is no separate FX scenario; a stronger peso lowers the margin
   (review rev-007).
   - (a) Base: 25%.
   - (b) 20%: EV 68,706, equity -360,194 (USD -4.52 per share).
   - (c) 30%: EV 133,258, equity -295,642 (USD -3.71 per share).
   - Fees of Ps.141.4m in 2025 relate mainly to the Notes restructuring (acc-006). They are in EBITDA as
     a recurring cost, which keeps the 2026 margin low. Should part of them be a financing cost?

4. **Working capital in distress.** The 2025 NWC is -46.85% of revenue. It includes unpaid suppliers and
   leases, debt-like items that are already in the bridge (acc-024, acc-025), condo down payments, and
   the VAT receivable (now in the bridge).
   - (a) Base: NWC changes by -15% of the revenue increase. The existing level is not paid down.
   - (b) Hold the 2025 ratio: EV 115,264, equity -313,636 (USD -3.93 per share). This result is
     distorted: the ratio contains debt-like items and the VAT receivable, which the bridge already
     counts (review rev-011).
   - (c) Normalise to -15% of revenue by 2029, which pays down distress payables: EV 85,926, equity
     -342,974 (USD -4.30 per share). This option needs your decision as the justification for the
     `nwc_direction_vs_history` warning. The NWC level also contains the VAT receivable, which the bridge
     already counts, so (c) double counts it too (rev-016).
   - The VAT receivable is at face value with no recovery date. It grew in 2025 (Ps.367.8m to Ps.416.7m),
     so recovery is slow (rev-016). Should it be discounted?

5. **Tax losses and the tax on the land transfer.** Unrecognised losses are Ps.1,904.8m (US$106.1m).
   Some expire in 2028, and losses in the trusts are ring-fenced (acc-030).
   - (a) Base: opening NOL zero, and the US$34.27m deferred tax on the held-for-sale land is paid at
     the transfer (in `other_claims`, review rev-002).
   - (b) Full US$106.1m NOL: EV 116,070, equity -312,830 (USD -3.92 per share). This is an upper bound,
     because the model does not apply expiry dates.
   - (c) If the entity that transfers the land can use its own losses, the US$34.27m tax falls away:
     equity -293,565 (USD -3.68 per share).
   - Which entities hold the losses?

6. **Maintenance reinvestment and terminal value.** The base uses Gordon growth with RONIC = WACC.
   Capex rises from 3% of revenue (2027) to the D&A level in 2035, so the last year is an approximate
   steady state (review rev-001, rev-014). The implied exit multiple is 3.5x EBITDA.
   - (a) Base: capex rises to D&A; Gordon growth with RONIC.
   - (b) Exit multiple 14.93x EBITDA (Damodaran US Hotel/Gaming, fact-043): EV 228,447, equity
     -200,453 (USD -2.51 per share). US peers trade without Mexico country risk and distress.
   - (c) Capex at 3% of revenue throughout (the explicit period is then inconsistent with the
     terminal value): EV 125,700, equity -303,200 (USD -3.80 per share).
   - Shape of the base ramp: 3%, 3%, 4%, 5%, 6%, 8%, 10%, 11%, 13% of revenue (2027-2035). The ramp is a
     judgment, not a contract schedule. Review round 2 notes two opposite problems:
     - The FF&E reserve is already expensed in EBITDA, so part of the ramp may count FF&E twice (rev-013).
     - 2035 is only where capex crosses D&A, and D&A is still rising (rev-014).
     Options (a) and (c) bound this choice. What steady-state maintenance capex do you expect for these
     hotels?
   - Cross-check: the base EV is far below the CBRE appraisals of the same hotels (US$326.4m + US$92.3m,
     fact-016, fact-017), while the bridge carries the land at appraised value (rev-019).

7. **Combined upside.** Run `20261125T232217Z` combines 1(b), 2(b), 3(c), 5(b) and 6(b). It gives equity
   of US$14.9m (USD 0.19 per share). The market price was USD 0.578 on 2025-12-31 (fact-032). Do you want
   a probability-weighted scenario summary instead of a single base case?

8. **Going concern.** The auditor reports substantial doubt (p.F-2). The DCF assumes a going concern and a
   consensual restructuring. A liquidation or reorganization scenario that moves assets away from ordinary
   shareholders (p.130, acc-033) is not modelled. Should one be added with a probability weight?
   There is no run, because the model has no scenario weighting and the filing gives no liquidation values.

9. **Share count.** The base uses 79,718,832 shares at the valuation date (fact-030). The report-date
   count is 82,082,332 after the SEPA issues in 2026, which raised about US$4.4m (acc-033). Keep the
   valuation-date count? Option (b), the report-date count plus the SEPA cash, gives equity -323,435
   (USD -3.94 per share).

10. **Tax on the Baja investment property.** A deferred tax of US$22.0m sits on the Baja land
    (acc-031). No sale is planned, so the base does not deduct it (review rev-003).
    - (a) Base: not deducted.
    - (b) Deducted: equity -349,835 (USD -4.39 per share).

11. **WACC for a company in default.** The cost of equity (11.21%) is below the pre-tax cost of debt
    (13%, the contractual Notes coupon) at the 28% target debt weight (review rev-005).
    - (a) Base: as described above, WACC 10.62%.
    - (b) Discount at the cost of equity (debt weight 0, WACC 11.21%): EV 94,782, equity -334,118
      (USD -4.19 per share). RONIC stays at 10.618% in this run, below the 11.21% discount rate, so
      the result also includes some value lost on terminal growth (rev-018).
    - Do you prefer a synthetic-rating cost of debt, or a distress premium on the cost of equity?

12. **Unexplained vendor items for 2021-2022.** The FY2025 20-F does not cover 2021-2022. So the Refinitiv
    normalized-EBIT gaps, asset-sale gains and FX gain of those years have no filing support (acc-011,
    acc-016, acc-017, acc-021, acc-022). No model input uses them, because the forecast starts from
    FY2025 and the margin history uses reported EBIT. There is no value impact and no run. Do you want
    the FY2022 and FY2023 filings added to `raw/` to close them?
