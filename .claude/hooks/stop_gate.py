"""Stop hook for the dcf-analyst: do not finish with unvalidated or unreviewed work.

Usage (agent frontmatter):  python "${CLAUDE_PROJECT_DIR}/.claude/hooks/stop_gate.py"

Checks every company touched in this session (assumptions.yaml or
report.template.md modified after the session started):

1. assumptions.yaml changed after the latest run      -> run python -m src.run
2. latest run failed                                  -> fix it, or write OPEN_QUESTIONS.md
3. report.template.md exists but the latest run has
   no review.yaml, or the review has open high findings -> run dcf-reviewer / resolve
4. report.md missing or older than the template/run   -> run python -m src.report

OPEN_QUESTIONS.md newer than the latest run releases checks 2-4: the agent may
stop to ask the user. Claude Code caps consecutive stop blocks, so a stuck agent
cannot loop forever.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import yaml


def _mtime(p: Path) -> float:
    return p.stat().st_mtime if p.exists() else 0.0


def problems(project: Path, since: float) -> list[str]:
    out: list[str] = []
    for root in sorted((project / "companies").glob("*")):
        a, tmpl = root / "assumptions.yaml", root / "report.template.md"
        if max(_mtime(a), _mtime(tmpl)) < since:
            continue                                     # not touched in this session
        name = root.name
        latest_file = root / "runs" / "LATEST"
        if not latest_file.exists():
            out.append(f"{name}: no run yet. Run `python -m src.run companies/{name}`.")
            continue
        run = root / "runs" / latest_file.read_text(encoding="utf-8").strip()
        manifest = run / "manifest.json"
        if _mtime(a) > _mtime(manifest):
            out.append(f"{name}: assumptions.yaml changed after run {run.name}. "
                       f"Run `python -m src.run companies/{name}`.")
            continue
        if _mtime(root / "OPEN_QUESTIONS.md") > _mtime(manifest):
            continue                                     # explicit hand-off to the user
        if not json.loads(manifest.read_text(encoding="utf-8")).get("passed"):
            out.append(f"{name}: run {run.name} failed validation. Fix the errors, justify "
                       f"warnings under `overrides`, or write companies/{name}/OPEN_QUESTIONS.md "
                       "with what you need from the user.")
            continue
        if tmpl.exists():
            review = run / "review.yaml"
            if not review.exists():
                out.append(f"{name}: run {run.name} has no review. Ask the dcf-reviewer "
                           f"subagent to review it before the report.")
                continue
            findings = (yaml.safe_load(review.read_text(encoding="utf-8")) or {}).get("findings", [])
            open_high = [f.get("id") for f in findings
                         if f.get("severity") == "high" and f.get("status", "open") == "open"]
            if open_high:
                out.append(f"{name}: open high-severity review findings {open_high}. Resolve "
                           "them (change assumptions and rerun) or mark them rejected with a reason.")
                continue
            if _mtime(root / "report.md") < max(_mtime(tmpl), _mtime(manifest)):
                out.append(f"{name}: report.md is missing or stale. Run "
                           f"`python -m src.report companies/{name}`.")
    return out


def main() -> int:
    data = json.load(sys.stdin)
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    tp = data.get("transcript_path")
    since = Path(tp).stat().st_ctime if tp and Path(tp).exists() else time.time() - 12 * 3600
    issues = problems(project, since)
    if issues:
        print(json.dumps({"decision": "block",
                          "reason": "Not finished:\n- " + "\n- ".join(issues)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
