"""run: the one command the agent uses to value a company.

    python -m src.run companies/MRNO

Steps:
1. Validate assumptions.yaml against the schema.
2. Run the model and validate.py (with history.json and raw/ if present).
3. Write runs/<timestamp>/: assumptions.yaml (snapshot), outputs.json,
   validator.json, manifest.json (hashes, git commit, pass/fail).
4. Print a short summary. Exit code 0 = passed, 1 = failed, 2 = invalid input.

The run folder is the only place report numbers may come from (see src/report.py).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
from pydantic import ValidationError

from src.model.dcf import value
from src.model.schema import Assumptions
from src.validate import validate


def _sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else None


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                             text=True, timeout=10)
        dirty = subprocess.run(["git", "status", "--porcelain", "src"], capture_output=True,
                               text=True, timeout=10).stdout.strip()
        return out.stdout.strip() + ("+dirty" if dirty else "") if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def run(company_dir: str | Path) -> int:
    root = Path(company_dir)
    apath, hpath = root / "assumptions.yaml", root / "history.json"
    try:
        a = Assumptions.model_validate(yaml.safe_load(apath.read_text(encoding="utf-8")))
    except (ValidationError, FileNotFoundError, yaml.YAMLError) as exc:
        print(f"INVALID INPUT: {apath}\n{exc}")
        return 2

    history = json.loads(hpath.read_text(encoding="utf-8")) if hpath.exists() else None
    report = validate(a, history, root)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = root / "runs" / run_id
    out.mkdir(parents=True, exist_ok=False)
    shutil.copy2(apath, out / "assumptions.yaml")
    report.to_json(out / "validator.json")
    try:
        value(a).to_json(out / "outputs.json")
    except Exception as exc:                     # model refused: validator already has it
        (out / "outputs.json").write_text(json.dumps({"error": str(exc)}), encoding="utf-8")

    manifest = {
        "run_id": run_id, "passed": report.passed,
        "assumptions_sha": _sha(apath), "history_sha": _sha(hpath),
        "betas_sha": _sha(root / "betas.json"),
        "code_commit": _git_commit(),
        "errors": len(report.errors),
        "unjustified_warnings": sum(not w.justified for w in report.warnings),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (root / "runs" / "LATEST").write_text(run_id, encoding="utf-8")

    s = report.summary
    print(f"run {run_id}: {'PASSED' if report.passed else 'FAILED'}")
    if s:
        print(f"  EV {s['enterprise_value']:,.1f} | equity {s['equity_value']:,.1f} | "
              f"per share {s['value_per_share']:.4f} | WACC {s['wacc']:.4%} | "
              f"TV share {s['tv_share_of_ev']:.0%}")
    for f in report.errors:
        print(f"  ERROR   {f.check}: {f.message}")
    for w in report.warnings:
        tag = "ok     " if w.justified else "WARNING"
        print(f"  {tag} {w.check}: {w.message}")
    print(f"  files: {out}")
    return 0 if report.passed else 1


class RunRefused(Exception):
    """The latest run cannot be used for analysis (missing, failed or stale)."""


def latest_passed(company_dir: str | Path) -> tuple[str, Path, Assumptions, dict]:
    """(run_id, run folder, assumptions snapshot, outputs) of the latest run, if it passed
    and its snapshot still gives the same value (the code did not change since)."""
    root = Path(company_dir)
    latest_file = root / "runs" / "LATEST"
    if not latest_file.exists():
        raise RunRefused(f"no run yet. Run `python -m src.run {company_dir}` first")
    run_id = latest_file.read_text(encoding="utf-8").strip()
    folder = root / "runs" / run_id
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if not manifest["passed"]:
        raise RunRefused(f"run {run_id} did not pass validation")
    a = Assumptions.model_validate(
        yaml.safe_load((folder / "assumptions.yaml").read_text(encoding="utf-8")))
    outputs = json.loads((folder / "outputs.json").read_text(encoding="utf-8"))
    if abs(value(a).value_per_share - outputs["value_per_share"]) > 1e-9:
        raise RunRefused(f"the snapshot of run {run_id} no longer gives outputs.json (code "
                         f"changed?). Run `python -m src.run {company_dir}` again")
    return run_id, folder, a, outputs


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python -m src.run companies/<TICKER>")
        raise SystemExit(2)
    raise SystemExit(run(sys.argv[1]))
