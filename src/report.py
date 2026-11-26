"""report: render report.md from a template and the latest passed run.

The agent writes companies/<T>/report.template.md with prose and placeholders.
Numbers appear only as placeholders, so every number in report.md comes from
the run output. Typed-in numbers in the template are rejected.

    python -m src.report companies/MRNO

Placeholders: {{key}} or {{key|fmt}}
    key   dotted path into outputs.json ("enterprise_value", "wacc.wacc",
          "years.0.revenue", "terminal.pv_nol"), "run_id", or a path into an
          analysis file of the same run, when it exists:
            sensitivity.<path>  runs/<id>/sensitivity.json (python -m src.sensitivity)
            scenarios.<path>    runs/<id>/scenarios.json   (python -m src.scenarios)
            montecarlo.<path>   runs/<id>/montecarlo.json  (python -m src.montecarlo)
          e.g. "sensitivity.tornado.0.label", "scenarios.weighted_value_per_share",
          "montecarlo.value_per_share.p10". A null value renders as "n/a".
    fmt   money (1,234.5), money0 (1,235), pct (12.3%), pct2 (12.34%),
          x (8.2x), num4 (0.1234), year (2026). Default: money.

Allowed literal numbers in prose: years (1990-2100), note/page refs like
p.F-41 or note 10, and numbers inside the YAML-free "Sources" section if
they are part of a filing reference. Anything else fails.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*(?:\|\s*([a-z0-9]+)\s*)?\}\}")
FORMATS = {
    "money": lambda v: f"{v:,.1f}",
    "money0": lambda v: f"{v:,.0f}",
    "pct": lambda v: f"{v:.1%}",
    "pct2": lambda v: f"{v:.2%}",
    "x": lambda v: f"{v:.1f}x",
    "num4": lambda v: f"{v:.4f}",
    "year": lambda v: f"{int(v)}",
}
# literal numbers that may appear in prose
ALLOWED_LITERAL = re.compile(
    r"(?<![\d.,])(?:19[9]\d|20\d\d|2100)(?![\d.,%])"          # years
    r"|p\.\s?F?-?\d+(?:-F?-?\d+)?"                             # page refs
    r"|[Nn]ote\s+\d+[a-z]?(?:\s?\(\d+\))?"                     # note refs
    r"|\b\d{1,2}(?:\.\d)?[a-z]?\)"                             # list markers like 1) or (2)
    r"|^\s*\d+\.\s"                                            # numbered list items
    r"|\bP\d{1,2}\b"                                            # percentile labels: P10, P90
    r"|\bv\d+\b|\bQ[1-4]\b|\b[A-Z]+-\d+\b|\b\d+-[A-Z]\b",     # v3, Q3, F-3, 20-F, 10-K
    re.MULTILINE,
)
EXTRAS = ("sensitivity", "scenarios", "montecarlo")
NUMBER = re.compile(r"(?<![A-Za-z_{])[-+]?\$?\d[\d,]*(?:\.\d+)?%?x?")


def _lookup(data, key: str):
    cur = data
    for part in key.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(key)
    return cur


def literal_numbers(template: str) -> list[str]:
    """Numbers typed into the template outside placeholders and allowed patterns."""
    text = PLACEHOLDER.sub(" ", template)
    text = ALLOWED_LITERAL.sub(" ", text)
    return [m.group(0) for m in NUMBER.finditer(text) if re.search(r"\d", m.group(0))]


def render(template: str, outputs: dict, run_id: str) -> str:
    bad = literal_numbers(template)
    if bad:
        raise ValueError("numbers typed into the template (use placeholders): " + ", ".join(bad[:10]))
    data = dict(outputs, run_id=run_id)

    def sub(m):
        key, fmt = m.group(1), m.group(2) or "money"
        if fmt not in FORMATS:
            raise ValueError(f"unknown format '{fmt}' in {{{{{key}|{fmt}}}}}")
        v = _lookup(data, key)
        if v is None:
            return "n/a"
        return str(v) if isinstance(v, str) else FORMATS[fmt](v)

    return PLACEHOLDER.sub(sub, template)


def main(company_dir: str) -> int:
    root = Path(company_dir)
    latest = (root / "runs" / "LATEST").read_text(encoding="utf-8").strip()
    run = root / "runs" / latest
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    if not manifest["passed"]:
        print(f"REFUSED: run {latest} did not pass validation; fix it before writing the report")
        return 1
    outputs = json.loads((run / "outputs.json").read_text(encoding="utf-8"))
    for extra in EXTRAS:                       # analysis files written for this run
        f = run / f"{extra}.json"
        if f.exists():
            outputs[extra] = json.loads(f.read_text(encoding="utf-8"))
    try:
        text = render((root / "report.template.md").read_text(encoding="utf-8"), outputs, latest)
    except (ValueError, KeyError) as exc:
        print(f"REFUSED: {exc}")
        return 1
    (root / "report.md").write_text(text, encoding="utf-8")
    print(f"wrote {root / 'report.md'} from run {latest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
