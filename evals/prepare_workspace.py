"""Prepare a clean workspace for one agent eval run.

    python -m evals.prepare_workspace mrno r1 [--dest ../dcf-eval-runs]

The workspace is a copy of the harness WITHOUT evals/, tests/, other companies,
proposed lessons, git history or the reference answer, plus the case's raw
inputs. A leakage scan fails if any copied file (outside raw/) contains a
number or phrase that would reveal the reference.

Then, in the workspace folder:   claude --agent dcf-analyst
and paste PROMPT.md. After the run:   python -m evals.score mrno r1
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import openpyxl
import yaml

REPO = Path(__file__).resolve().parent.parent
CASES = REPO / "evals" / "agent_cases"
DEFAULT_DEST = REPO.parent / "dcf-eval-runs"

COPY = ["src", ".claude/agents", ".claude/hooks", ".claude/skills", "CLAUDE.md",
        "pyproject.toml", "playbook/lessons/README.md", "playbook/lessons/approved"]
SKIP = re.compile(r"__pycache__|\.pyc$|settings\.local\.json$")


def load_case(name: str) -> dict:
    return yaml.safe_load((CASES / name / "case.yaml").read_text(encoding="utf-8"))


def _copy(src: Path, dst: Path):
    if src.is_dir():
        for p in src.rglob("*"):
            if p.is_file() and not SKIP.search(p.as_posix()):
                t = dst / p.relative_to(src)
                t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, t)
    elif src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _sheets_only(src: Path, sheets: list[str], dst: Path):
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    out = openpyxl.Workbook()
    out.remove(out.active)
    for name in sheets:
        ws = out.create_sheet(name)
        for row in wb[name].iter_rows(values_only=True):
            ws.append(list(row))
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst)


def leak_tokens(reference: dict) -> set[str]:
    """Distinctive strings from the reference: level values (formatted several ways)."""
    tokens: set[str] = set()

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) >= 1000:
            whole = int(round(abs(x)))
            tokens.update({f"{whole:,}", str(whole), f"{abs(x):,.1f}", f"{abs(x):.1f}"})
    walk(reference)
    return {t for t in tokens if len(t.replace(",", "")) >= 5}


def scan(root: Path, tokens: set[str], extra: list[str]) -> list[str]:
    hits = []
    pats = [re.compile(re.escape(t)) for t in tokens] + [re.compile(p) for p in extra]
    for p in root.rglob("*"):
        if not p.is_file() or "raw" in p.relative_to(root).parts or p.suffix in (".xlsx", ".pyc"):
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for rx in pats:
            if rx.search(text):
                hits.append(f"{p.relative_to(root)}: {rx.pattern}")
    return hits


def prepare(case_name: str, run: str, dest: Path = DEFAULT_DEST) -> Path:
    case = load_case(case_name)
    ws = dest / f"{case_name}-{run}"
    if ws.exists():
        raise SystemExit(f"{ws} exists; choose a new run id")
    for rel in COPY:
        _copy(REPO / rel, ws / rel)
    (ws / "playbook" / "lessons" / "proposed").mkdir(parents=True, exist_ok=True)

    raw = ws / "companies" / case["ticker"] / "raw"
    raw.mkdir(parents=True)
    for item in case["inputs"]:
        if "from" in item:
            shutil.copy2(REPO / item["from"], raw / item["to"])
        else:
            spec = item["refinitiv_sheets"]
            _sheets_only(REPO / spec["from"], spec["sheets"], raw / item["to"])

    (ws / "PROMPT.md").write_text(case["prompt"], encoding="utf-8")
    (ws / "RUN.md").write_text(
        f"# Eval run {case_name}-{run}\n\n"
        f"1. Open a terminal in this folder.\n"
        f"2. Start: `claude --agent dcf-analyst`. Trust the folder when asked (hooks need it).\n"
        f"3. Paste the text of PROMPT.md. Do not answer questions during the run.\n"
        f"4. When it stops, run in the harness repo: `python -m evals.score {case_name} {run}`.\n",
        encoding="utf-8")

    ref = yaml.safe_load((CASES / case_name / case["reference"]).read_text(encoding="utf-8"))
    hits = scan(ws, leak_tokens(ref), [r"(?i)\bMRNO v[34]\b", r"reference_v4"])
    if hits:
        shutil.rmtree(ws)
        raise SystemExit("LEAK: reference information in the workspace:\n  " + "\n  ".join(hits))
    return ws


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("run")
    ap.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    a = ap.parse_args(argv)
    ws = prepare(a.case, a.run, a.dest)
    print(f"workspace ready: {ws}\nnext: see {ws / 'RUN.md'}")


if __name__ == "__main__":
    sys.exit(main())
