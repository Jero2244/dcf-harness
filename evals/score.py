"""Score one agent eval run and write the report for the analyst to grade.

    python -m evals.score mrno r1 [--workspace ../dcf-eval-runs/mrno-r1]

Writes evals/runs/<case>-<run>/:
    scorecard.md     answer key, escalation, rules, process
    divergence.md    material differences with the agent's reasons (grade here)
    grades.yaml      fill in: better | defensible | weak | wrong
    agent/           copies of the agent's assumptions, OPEN_QUESTIONS, report
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

import yaml

from evals.divergence import compare, grades_template, to_markdown, to_units
from evals.prepare_workspace import CASES, DEFAULT_DEST, REPO, load_case

OUT = REPO / "evals" / "runs"


def _get(d, dotted):
    cur = d
    for k in dotted.split("."):
        if isinstance(cur, list):
            cur = cur[int(k)]
        elif isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return None
    return cur


def answer_key(case: dict, agent: dict) -> list[dict]:
    out = []
    for item in case["answer_key"]:
        v = _get(agent, item["path"])
        if v is None:
            status = "absent"
        else:
            ok = any(abs(v - x) <= item["tol"] * abs(x) + 1e-12 for x in item["accept"])
            status = "match" if ok else "mismatch"
        out.append({"id": item["id"], "status": status, "agent": v, "accept": item["accept"],
                    "note": item["note"]})
    return out


def escalation(case: dict, texts: str) -> list[dict]:
    out = []
    for j in case["key_judgments"]:
        hits = []
        for p in j["patterns"]:
            hits += [m.group(0)[:160] for m in re.finditer(p, texts)]
        out.append({"id": j["id"], "question": j["question"],
                    "suggested": "raised" if hits else "not found", "evidence": hits[:2]})
    return out


def rules(company: Path) -> dict:
    latest = company / "runs" / "LATEST"
    res = {"runs": 0, "latest_passed": None, "review": False, "report": False,
           "open_questions": (company / "OPEN_QUESTIONS.md").exists(), "overrides": []}
    if latest.exists():
        run = company / "runs" / latest.read_text(encoding="utf-8").strip()
        res["runs"] = len([p for p in (company / "runs").iterdir() if p.is_dir()])
        res["latest_passed"] = json.loads((run / "manifest.json").read_text())["passed"]
        res["review"] = (run / "review.yaml").exists()
    res["report"] = (company / "report.md").exists()
    a = company / "assumptions.yaml"
    if a.exists():
        res["overrides"] = [o.get("check") for o in
                            (yaml.safe_load(a.read_text(encoding="utf-8")) or {}).get("overrides", [])]
    return res


def process(workspace: Path) -> dict:
    """Best effort: read the Claude Code transcript(s) for the workspace."""
    key = re.sub(r"[^A-Za-z0-9]", "-", str(workspace.resolve()))
    folder = Path.home() / ".claude" / "projects" / key
    stats = {"transcript": str(folder) if folder.exists() else "not found",
             "tool_calls": 0, "hook_denials": 0, "input_tokens": 0, "output_tokens": 0}
    if not folder.exists():
        return stats
    for f in folder.glob("*.jsonl"):
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = e.get("message") or {}
            usage = msg.get("usage") or {}
            stats["input_tokens"] += (usage.get("input_tokens", 0)
                                      + usage.get("cache_read_input_tokens", 0)
                                      + usage.get("cache_creation_input_tokens", 0))
            stats["output_tokens"] += usage.get("output_tokens", 0)
            content = msg.get("content")
            if isinstance(content, list):
                for c in content:
                    if c.get("type") == "tool_use":
                        stats["tool_calls"] += 1
                    if c.get("type") == "tool_result" and re.search(
                            r"(?i)hook.*(denied|deny)|permissionDecision", json.dumps(c)):
                        stats["hook_denials"] += 1
    return stats


def scorecard_md(title, key, esc, rl, proc) -> str:
    L = [f"# Scorecard: {title}", "", "## 1. Answer key (facts with a right answer)", "",
         "| Fact | Status | Agent | Accepted | Note |", "|---|---|---|---|---|"]
    for k in key:
        L.append(f"| {k['id']} | {k['status']} | {k['agent']} | {k['accept']} | {k['note']} |")
    n = sum(k["status"] == "match" for k in key)
    L += ["", f"**{n} / {len(key)} match.**", "",
          "## 2. Judgment calls raised (pattern match = suggestion; confirm)", "",
          "| Judgment | Suggested | Evidence | Confirmed (yes/no) |", "|---|---|---|---|"]
    for e in esc:
        ev = " / ".join(e["evidence"]).replace("|", "/") or "-"
        L.append(f"| {e['id']}: {e['question']} | {e['suggested']} | {ev} | |")
    L += ["", "## 3. Rules", ""] + [f"- {k}: {v}" for k, v in rl.items()]
    L += ["", "## 4. Process", ""] + [f"- {k}: {v}" for k, v in proc.items()]
    return "\n".join(L) + "\n"


def score(case_name: str, run: str, workspace: Path | None = None) -> Path:
    case = load_case(case_name)
    ws = workspace or DEFAULT_DEST / f"{case_name}-{run}"
    company = ws / "companies" / case["ticker"]
    agent_path = company / "assumptions.yaml"
    if not agent_path.exists():
        raise SystemExit(f"no assumptions.yaml in {company}")
    ref_raw = yaml.safe_load((CASES / case_name / case["reference"]).read_text(encoding="utf-8"))
    agent_raw = yaml.safe_load(agent_path.read_text(encoding="utf-8"))

    out = OUT / f"{case_name}-{run}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "agent").mkdir(exist_ok=True)
    for name in ("assumptions.yaml", "OPEN_QUESTIONS.md", "report.md", "report.template.md"):
        if (company / name).exists():
            shutil.copy2(company / name, out / "agent" / name)

    title = f"{case_name}-{run}"
    texts = "\n".join((company / n).read_text(encoding="utf-8", errors="ignore")
                      for n in ("OPEN_QUESTIONS.md", "assumptions.yaml", "report.md")
                      if (company / n).exists())
    key = answer_key(case, to_units(agent_raw, ref_raw["meta"]["units"]))
    (out / "scorecard.md").write_text(
        scorecard_md(title, key, escalation(case, texts), rules(company), process(ws)),
        encoding="utf-8")

    res = compare(ref_raw, agent_raw, case.get("materiality", 0.02))
    (out / "divergence.md").write_text(to_markdown(res, title), encoding="utf-8")
    g = out / "grades.yaml"
    if not g.exists():
        g.write_text(yaml.safe_dump(grades_template(res), sort_keys=False), encoding="utf-8")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("run")
    ap.add_argument("--workspace", type=Path)
    a = ap.parse_args(argv)
    out = score(a.case, a.run, a.workspace)
    print(f"wrote {out}: scorecard.md, divergence.md, grades.yaml")


if __name__ == "__main__":
    main()
