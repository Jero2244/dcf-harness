"""Value impact of each open question: re-runs dcf_model.py with one override at a time."""
import io, contextlib

def run(**ov):
    src = open("dcf_model.py", encoding="utf-8").read()
    # crude but transparent: replace assumption lines then exec
    for k, v in ov.items():
        lines = src.splitlines()
        for i, l in enumerate(lines):
            if l.startswith(k + " = ") or l.startswith(k + " ="):
                lines[i] = f"{k} = {v}"
                break
        else:
            raise KeyError(k)
        src = "\n".join(lines)
    g = {"__name__": "scen"}
    exec(compile(src, "dcf_model_scen", "exec"), g)
    return g["ev"], g["equity"], g["vps"]

cases = {
 "BASE": {},
 "Q1 WACC: Kd 9% (normalised BB)": {"KD": 0.09},
 "Q1 WACC: debt weight 60%": {"WD": 0.60},
 "Q1 WACC: +3% distress premium on Ke": {"CRP": 0.0546},
 "Q2 Cancun upside: rev/key 1.40x by 2030, margin 30%": {"rpk_path": "[0.95, 1.05, 1.20, 1.32, 1.40]", "m_cun": "[-0.02, 0.10, 0.18, 0.24, 0.28, 0.30, 0.30, 0.30, 0.30, 0.30]"},
 "Q2 Cancun downside: rev/key flat 1.0x to 2030, margin 20%": {"rpk_path": "[0.90, 0.95, 1.00, 1.00, 1.00]", "m_cun": "[-0.05, 0.03, 0.10, 0.15, 0.18, 0.20, 0.20, 0.20, 0.20, 0.20]"},
 "Q3 Terminal growth 2.0%": {"G": 0.02},
 "Q3 Terminal growth 4.0%": {"G": 0.04},
 "Q4 No haircuts on land/condos (book/CBRE)": {"inv_property": "bs(1_415_000_000)", "condos": "(CBRE_RESID - GMP_RESID_EXVAT)", "other_land": "(ppe - 92_300 - 326_400 - CBRE_RESID - ffe_equipment - beach_club)"},
 "Q4 Land haircut 50%": {"inv_property": "bs(1_415_000_000) * 0.5", "other_land": "(ppe - 92_300 - 326_400 - CBRE_RESID - ffe_equipment - beach_club) * 0.5", "condos": "(CBRE_RESID - GMP_RESID_EXVAT) * 0.6"},
 "Q5 Excess payables not a claim": {"excess_payables": "0.0"},
 "Q6 VAT receivable excluded": {"vat": "0.0"},
 "Q7 Debt at carrying value (net of costs)": {"unamortised_costs": "0.0"},
 "Q8 Corporate costs 3.0m from 2027": {"corp": "[6000, 3000]"},
 "Q1b ERP 4.46% (US implied incl. US default spread)": {"ERP": 0.0446},
 "Q12 Terminal D&A kept at 15.8m (tax shield)": {"TERMINAL_DA": 15800.0},
 "Q13 Key money not repayable": {"other_claims": "sum(v for k, v in other_claims_items.items() if k != 'key_money_repayable')"},
 "Q14 Other-land residual: zero (already in hotel appraisals)": {"other_land": "0.0"},
 "Q14 Other-land residual: +50% (beach club & FF&E also land)": {"other_land": "(ppe - 92_300 - 326_400 - CBRE_RESID) * (1 - 0.30)"},
}
if __name__ == "__main__":
    with contextlib.redirect_stdout(io.StringIO()):
        b = run()
    print(f"{'case':60s} {'EV':>10s} {'equity':>10s} {'per sh':>8s} {'d/sh':>7s}")
    for name, ov in cases.items():
        ev, eq, v = run(**ov)
        print(f"{name:60s} {ev:10,.0f} {eq:10,.0f} {v:8.2f} {v-b[2]:7.2f}")
    # appraisal cross-check: hotels at appraisals instead of DCF
    ev_app = 92_300 + 326_400
    eq_app = b[1] - b[0] + ev_app
    print(f"{'X-check: hotels at appraisal values (92.3m + 326.4m)':60s} {ev_app:10,.0f} {eq_app:10,.0f} {eq_app/79_718.832:8.2f}")
