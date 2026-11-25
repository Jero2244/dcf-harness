# Lessons

A lesson records something a run taught that applies beyond one company.

- `proposed/`: written by the dcf-analyst (the only lesson folder it may write).
- `approved/`: the user moves a lesson here after review. Agents never write here.
  The analyst applies every approved lesson whose `trigger` matches the company.

An approved lesson should then become something stronger:
- a **method card** change (`.claude/skills/build-dcf/methods/`) if it is judgment,
- a **validator rule** (`src/validate.py`) if it can be measured,
- a **new method** (`src/model/methods.py`) if no method fits,
and an **eval case** with the mistake planted, so it cannot come back.

## Format

```yaml
id: les-mrno-001
trigger: "nwc_pct_revenue_last < -0.3 and going concern doubt in the filing"
observed: "what went wrong or what was learned, with numbers from runs"
fix: "what to do next time"
evidence: ["companies/MRNO/runs/<id>/review.yaml#rev-002", "filing:20-F_2025.htm p.F-12"]
scope: "which companies it applies to"
value_impact: "value effect measured in runs"
```
