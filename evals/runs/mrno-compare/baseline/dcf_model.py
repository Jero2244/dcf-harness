"""
Murano Global Investments PLC (MRNO) - FCFF DCF
Valuation date 2025-12-31, USD thousands. Sources: raw/20-F_2025.htm (FY2025 20-F, MXN),
raw/refinitiv_MRNO.xlsx (cross-check only). Run: python dcf_model.py  -> writes results.yaml, model_output.csv
Assumptions marked [PROV] are provisional base cases; see OPEN_QUESTIONS.md.
"""
import csv

# ---------------------------------------------------------------- FX and conversions
FX_AVG_2025 = 1 / 0.052215077897006   # MXN per USD, 2025 average (Refinitiv avg FX field) ~19.15
FX_YE_2025 = 17.9528                   # MXN per USD at 31-Dec-2025 (20-F convenience rate)
bs = lambda mxn: mxn / FX_YE_2025 / 1000.0      # MXN pesos -> USD thousands (balance sheet)
pl = lambda mxn: mxn / FX_AVG_2025 / 1000.0     # MXN pesos -> USD thousands (P&L)

# ---------------------------------------------------------------- 2025 base (20-F P&L, MXN)
REV_2025_MXN = 1_140_545_581
REV_VIVID, REV_ANDAZ, REV_MONDRIAN = 561.5e6, 412.5e6, 192.8e6   # Item 5 by hotel (sum 1,166.8m)
SCALE = REV_2025_MXN / (REV_VIVID + REV_ANDAZ + REV_MONDRIAN)    # reconcile to reported revenue
rev_cdmx_2025 = pl((REV_ANDAZ + REV_MONDRIAN) * SCALE)
rev_cun_2025 = pl(REV_VIVID * SCALE)
OPEX_2025 = 1_550_732_190; DA_2025 = 288_435_624
ebitda_2025_reported = pl(REV_2025_MXN - (OPEX_2025 - DA_2025))           # ~ -6.4m USD
# normalisation: loan-cost amortisation in "Other costs" (30.3m) + restructuring share of "Fees" [PROV 100m of 141.4m] + donations
ebitda_2025_adj = ebitda_2025_reported + pl(30_289_106 + 100_000_000 + 5_557_586)

# ---------------------------------------------------------------- forecast drivers
YEARS = list(range(2026, 2036))
N = len(YEARS)
# Mexico City (Andaz 213 + Mondrian 183 keys): USD revenue growth
g_cdmx = [0.05, 0.045, 0.04, 0.04, 0.04, 0.035, 0.035, 0.03, 0.03, 0.03]
m_cdmx = [0.18, 0.20, 0.22, 0.24, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25]   # hotel EBITDA margin after mgmt fees & FF&E reserve
# Cancun GIC I hotel: 400 keys in 2026 (operator switch Hyatt->Ennismore Q3-26), 566 keys from 2027
keys_cun = [400] + [566] * (N - 1)
rev_per_key_2025 = rev_cun_2025 / 400
rpk_path = [0.95, 1.00, 1.10, 1.18, 1.23]          # multiple of 2025 revenue/key, 2026-2030 (ramp) [PROV]
for i in range(5, N):
    rpk_path.append(rpk_path[-1] * (1.035 if i < 8 else 1.03))
m_cun = [-0.02, 0.08, 0.15, 0.20, 0.23, 0.25, 0.25, 0.25, 0.25, 0.25]  # [PROV]
corp = [6000, 4500]                                   # corporate/holding costs (USD k) [PROV]
for i in range(2, N):
    corp.append(corp[-1] * 1.03)

TAX_RATE = 0.30                                       # Mexican statutory ISR
NOL_POOL = bs(1_904_835_875)                          # unrecognised tax losses (note 13), expire 2028-2035
NOL_EXPIRY = {2028: bs(463_327_909)}                  # 2018 vintage expires 2028; rest after 2030+
GMP_HOTEL_EXVAT = 15_000.004 / 1.16                   # GMP hotel component USD 15.0m incl. VAT (Item 4)
growth_capex = [0.8 * GMP_HOTEL_EXVAT, 0.2 * GMP_HOTEL_EXVAT] + [0] * (N - 2)
MAINT_CAPEX_PCT = 0.03                                # structural/renovation capex on top of expensed FF&E reserve [PROV]
NWC_PCT = -0.05                                       # operating NWC as % revenue (hotels: negative) [PROV]
DA_2026 = 15_000.0                                    # ~2025 D&A (MXN 288.4m = USD 15.1m)
DA_LATER = 15_800.0                                   # + depreciation of 166-key completion (GMP) from 2027 [PROV]
TERMINAL_DA = None                                    # None -> terminal D&A = terminal capex (steady state) [PROV]

# ---------------------------------------------------------------- WACC
RF = 0.0418          # US 10y Treasury, 31-Dec-2025 close (H.15)
ERP = 0.0423         # mature-market ERP, Damodaran ctryprem table updated 5-Jan-2026 (Aaa countries)
CRP = 0.0246         # Mexico CRP, Damodaran ctryprem 5-Jan-2026 (Baa2; total ERP 6.69%)
BETA_U = 0.88        # Damodaran Jan-2026 Hotel/Gaming unlevered beta corrected for cash (63 firms)
WD = 0.45            # target debt / capital [PROV]
KD = 0.11            # pre-tax cost of debt = 2031 Notes cash coupon [PROV]
beta_l = BETA_U * (1 + (1 - TAX_RATE) * WD / (1 - WD))
ke = RF + beta_l * ERP + CRP
wacc = (1 - WD) * ke + WD * KD * (1 - TAX_RATE)
G = 0.03             # terminal USD nominal growth [PROV]
MID_YEAR = True

# ---------------------------------------------------------------- projection
rev, ebitda, da, ebit, tax, capex, dnwc, fcff = ([] for _ in range(8))
r_cdmx, r_cun = rev_cdmx_2025, None
nol = NOL_POOL
prev_rev = pl(REV_2025_MXN)
rev_cdmx_l, rev_cun_l = [], []
for i, y in enumerate(YEARS):
    r_cdmx = r_cdmx * (1 + g_cdmx[i])
    r_cun = keys_cun[i] * rev_per_key_2025 * rpk_path[i]
    R = r_cdmx + r_cun
    E = r_cdmx * m_cdmx[i] + r_cun * m_cun[i] - corp[i]
    rev_cdmx_l.append(r_cdmx); rev_cun_l.append(r_cun)
    maint = MAINT_CAPEX_PCT * R
    cx = maint + growth_capex[i]
    rev.append(R); ebitda.append(E); capex.append(cx)
for i in range(N):
    da.append(DA_2026 if i == 0 else DA_LATER)
for i, y in enumerate(YEARS):
    EB = ebitda[i] - da[i]
    ebit.append(EB)
    if y in NOL_EXPIRY:   # expire unused 2018 vintage (simplified: oldest first used)
        used_so_far = NOL_POOL - nol
        nol = max(0.0, nol - max(0.0, NOL_EXPIRY[y] - used_so_far))
    if EB > 0:
        use = min(nol, EB); nol -= use
        tax.append(TAX_RATE * (EB - use))
    else:
        tax.append(0.0)
    d = NWC_PCT * (rev[i] - (rev[i - 1] if i else prev_rev))
    dnwc.append(d)
    fcff.append(EB - tax[i] + da[i] - capex[i] - dnwc[i])

disc = [(1 + wacc) ** -((i + 0.5) if MID_YEAR else (i + 1)) for i in range(N)]
pv_fcff = sum(f * d for f, d in zip(fcff, disc))
# terminal: normalised FCFF with full tax (NOLs exhausted/expired by then), D&A = capex
capex_T = capex[-1] * (1 + G)
da_T = capex_T if TERMINAL_DA is None else TERMINAL_DA
ebit_T = ebitda[-1] * (1 + G) - da_T
fcff_T = ebit_T * (1 - TAX_RATE) + da_T - capex_T - NWC_PCT * rev[-1] * G
tv = fcff_T / (wacc - G)
pv_tv = tv * (1 + wacc) ** -(N - (0.5 if MID_YEAR else 0))   # mid-year consistent Gordon
ev = pv_fcff + pv_tv

# ---------------------------------------------------------------- bridge (balance sheet at YE FX)
cash = bs(273_739_514)                                # cash incl. restricted cash
held_for_sale = bs(2_263_767_616)                     # Cancun units 3 & 5, earmarked as PIK to NAFIN/Finamo
inv_property = bs(1_415_000_000) * (1 - 0.30)         # Bajamar industrial land, 30% haircut [PROV]
CBRE_RESID = 134_300.0                                # CBRE value of GIC I residential component
GMP_RESID_EXVAT = 42_700.238 / 1.16
condos = (CBRE_RESID - GMP_RESID_EXVAT) * 0.80        # less cost to complete, 20% realisation haircut [PROV]
ppe = bs(12_812_413_318)
ffe_equipment = bs(15_505_880 + 234_168 + 1_138_487 + 222_146_244 + 533_762)
beach_club = 29_000.0                                 # ~cost (US$9.4m land + US$20m ALG-funded construction), treated as operating
other_land = (ppe - 92_300 - 326_400 - CBRE_RESID - ffe_equipment - beach_club) * (1 - 0.30)  # GIC II & other land [PROV]
vat = bs(416_713_680)                                 # VAT receivable from construction
non_op = held_for_sale + inv_property + condos + other_land + vat

debt_carrying = bs(10_719_644_941)                    # incl. accrued interest 916.6m
unamortised_costs = bs(15_692_913 + 4_191_139 + 17_888_282 + 186_718_865)
debt_related = bs(198_079_907)
debt = debt_carrying + unamortised_costs + debt_related   # claim (face) value
leases = bs(173_913_074 + 7_648_754)
minorities = 0.0
trade_payables = bs(674_663_277)
excess_payables = max(0.0, trade_payables - 0.10 * pl(REV_2025_MXN))   # stretched/construction payables [PROV]
other_claims_items = {
    "deferred_underwriting_fee": bs(53_858_400),
    "warrant_liability_fair_value": bs(7_965_416),
    "exitus_equity_kicker_unrecognised": 3_102.985,
    "employee_benefits": bs(11_858_640),
    "income_tax_and_ptu_payable": bs(6_985_159 + 1_917_799),
    "condo_down_payments": bs(105_418_209),          # note 15; guest deferred revenue (Ps89.7m) stays in NWC
    "key_money_repayable": bs(81_923_098),           # note 3(r): unamortised key money, repayable on HMA termination (Hyatt GIC I) [PROV]
    "excess_trade_payables": excess_payables,
}
other_claims = sum(other_claims_items.values())
equity = ev + cash + non_op - debt - leases - minorities - other_claims
SHARES = 79_718.832                                   # thousand shares at 31-Dec-2025 (20-F Item 7 / note 17)
vps = equity / SHARES

# ---------------------------------------------------------------- checks
for i in range(N):
    assert abs(ebit[i] - (ebitda[i] - da[i])) < 1e-6
    assert abs(fcff[i] - (ebit[i] - tax[i] + da[i] - capex[i] - dnwc[i])) < 1e-6
assert abs(ev - (pv_fcff + pv_tv)) < 1e-6
assert abs(equity - (ev + cash + non_op - debt - leases - minorities - other_claims)) < 1e-6
assert abs(vps - equity / SHARES) < 1e-9


def sensitivity():
    out = []
    for w in (wacc - 0.01, wacc, wacc + 0.01):
        row = []
        for g in (G - 0.01, G, G + 0.01):
            dsc = [(1 + w) ** -(i + 0.5) for i in range(N)]
            p = sum(f * d for f, d in zip(fcff, dsc))
            c_T = capex[-1] * (1 + g); d_T = c_T if TERMINAL_DA is None else TERMINAL_DA
            e_T = ebitda[-1] * (1 + g) - d_T
            f_T = e_T * (1 - TAX_RATE) + d_T - c_T - NWC_PCT * rev[-1] * g
            t = f_T / (w - g) * (1 + w) ** -(N - 0.5)
            row.append((p + t + cash + non_op - debt - leases - other_claims) / SHARES)
        out.append((w, row))
    return out


if __name__ == "__main__":
    r = lambda x: round(x, 1)
    print(f"2025 EBITDA reported {ebitda_2025_reported:,.0f}  adjusted {ebitda_2025_adj:,.0f}")
    print(f"beta_L {beta_l:.3f} ke {ke:.4f} wacc {wacc:.4f}")
    hdr = ["year", "rev_cdmx", "rev_cancun", "revenue", "ebitda", "da", "ebit", "tax", "capex", "dnwc", "fcff", "disc", "pv"]
    rows = [[y, r(rev_cdmx_l[i]), r(rev_cun_l[i]), r(rev[i]), r(ebitda[i]), r(da[i]), r(ebit[i]), r(tax[i]),
             r(capex[i]), r(dnwc[i]), r(fcff[i]), round(disc[i], 4), r(fcff[i] * disc[i])] for i, y in enumerate(YEARS)]
    with open("model_output.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(hdr); w.writerows(rows)
    for row in [hdr] + rows:
        print(*row, sep="\t")
    print(f"PV explicit {pv_fcff:,.0f}  TV {tv:,.0f}  PV TV {pv_tv:,.0f}  EV {ev:,.0f}")
    print(f"cash {cash:,.0f} non-op {non_op:,.0f} (HFS {held_for_sale:,.0f}, IP {inv_property:,.0f}, condos {condos:,.0f}, land {other_land:,.0f}, VAT {vat:,.0f})")
    print(f"debt {debt:,.0f} leases {leases:,.0f} other {other_claims:,.0f} {other_claims_items}")
    print(f"equity {equity:,.0f}  per share {vps:.3f}")
    for w_, row in sensitivity():
        print(f"WACC {w_:.3%}: " + "  ".join(f"{v:.2f}" for v in row))

    L = lambda xs: "[" + ", ".join(f"{x:.1f}" for x in xs) + "]"
    y = f"""forecast_years: [{', '.join(map(str, YEARS))}]
revenue: {L(rev)}
ebitda: {L(ebitda)}
da: {L(da)}
ebit: {L(ebit)}
tax_paid: {L(tax)}
capex: {L(capex)}
delta_nwc: {L(dnwc)}
fcff: {L(fcff)}
discounting: {{convention: "mid_year", discount_rate: {wacc:.4f}}}
wacc: {{risk_free: {RF}, erp: {ERP}, beta: {beta_l:.3f}, country_risk: {CRP},
       cost_of_debt_pretax: {KD}, tax_rate: {TAX_RATE}, debt_weight: {WD}}}
terminal: {{method: "gordon_growth", growth: {G}, terminal_value: {tv:.1f}, pv_terminal_value: {pv_tv:.1f}}}
pv_explicit_fcff: {pv_fcff:.1f}
enterprise_value: {ev:.1f}
bridge: {{cash: {cash:.1f}, non_operating_assets: {non_op:.1f}, debt: {debt:.1f}, lease_liabilities: {leases:.1f},
         minorities: {minorities:.1f}, other_claims: {other_claims:.1f}}}
equity_value: {equity:.1f}
shares_diluted: {SHARES}
value_per_share: {vps:.3f}
key_assumptions:
  - {{item: "WACC", value: {wacc:.4f}, source: "rf 4.18% UST10y 31-Dec-25 (H.15); ERP 4.23% + Mexico CRP 2.46% (Damodaran ctryprem 5-Jan-26); beta_u 0.88 Hotel/Gaming (Damodaran Jan-26) relevered at 45% D/C; Kd 11% (2031 Notes coupon)", rationale: "USD CAPM + country risk, target capital structure (market weights meaningless in distress)"}}
  - {{item: "Terminal growth", value: {G}, source: "assumption", rationale: "USD nominal long-run inflation plus small real growth"}}
  - {{item: "Cancun keys", value: "400 in 2026, 566 from 2027", source: "20-F note 1 / term sheet (Mondrian, Ennismore)", rationale: "166 keys open end Q4-2026 under GMP US$15.0m"}}
  - {{item: "Cancun revenue per key", value: "0.95x 2025 in 2026 rising to 1.23x by 2030, then +3-3.5%", source: "2025 Vivid revenue Ps561.5m (Item 5); assumption", rationale: "operator transition then ramp-up of a 2-year-old resort"}}
  - {{item: "Stabilised hotel EBITDA margin", value: 0.25, source: "assumption; consistent with Insurgentes appraisal (US$92.3m, 12.5% DCF)", rationale: "owner EBITDA after management fees and expensed FF&E reserve"}}
  - {{item: "Corporate costs", value: "USD 6.0m 2026, 4.5m 2027, +3%/yr", source: "2025 Fees Ps141.4m incl. restructuring advisers", rationale: "restructuring costs fall away after 2026"}}
  - {{item: "Capex", value: "GMP hotel US$12.9m ex-VAT 2026-27 + 3% of revenue", source: "20-F Item 4 GMP agreement; assumption", rationale: "FF&E reserve already expensed in opex"}}
  - {{item: "Tax", value: "30%, NOL pool US${NOL_POOL:,.0f}k", source: "20-F note 13", rationale: "cash tax shielded by unrecognised losses"}}
  - {{item: "Non-operating assets", value: {non_op:.1f}, source: "20-F notes 7, 8; CBRE residential US$134.3m less GMP US$36.8m ex-VAT", rationale: "land at book (HFS) or with 30% haircut; condos 20% realisation haircut"}}
  - {{item: "Debt", value: {debt:.1f}, source: "20-F note 10 (Ps10,719.6m + unamortised costs) and note 6 related parties", rationale: "claim value incl. accrued interest"}}
  - {{item: "Shares", value: {SHARES}, source: "20-F Item 7: 79,718,832 at 31-Dec-2025", rationale: "post-YE SEPA shares excluded with their cash; warrants (US$11.50) out of the money"}}
"""
    with open("results.yaml", "w") as f:
        f.write(y)
