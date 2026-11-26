"""Hook scripts, called as Claude Code calls them: JSON on stdin, decision on stdout."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

HOOKS = Path(__file__).parent.parent / ".claude" / "hooks"


def call(script, payload, *args, project=None):
    env = dict(os.environ)
    if project:
        env["CLAUDE_PROJECT_DIR"] = str(project)
    r = subprocess.run([sys.executable, str(HOOKS / script), *args], input=json.dumps(payload),
                       capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


def denied(out):
    return bool(out) and out["hookSpecificOutput"]["permissionDecision"] == "deny"


# ---------------------------------------------------------------- write guard


def write(path, project, agent_type=None, key="file_path"):
    p = {"tool_name": "Write", "cwd": str(project), "tool_input": {key: str(project / path)}}
    if agent_type:
        p["agent_type"] = agent_type
    return p


@pytest.mark.parametrize("role,path,ok", [
    ("dcf-analyst", "companies/MRNO/assumptions.yaml", True),
    ("dcf-analyst", "companies/MRNO/report.template.md", True),
    ("dcf-analyst", "companies/MRNO/OPEN_QUESTIONS.md", True),
    ("dcf-analyst", "playbook/lessons/proposed/les-001.yaml", True),
    ("dcf-analyst", "companies/MRNO/report.md", False),          # rendered only
    ("dcf-analyst", "companies/MRNO/runs/X/outputs.json", False),
    ("dcf-analyst", "companies/MRNO/raw/20-F_2025.htm", False),
    ("dcf-analyst", "src/model/dcf.py", False),
    ("dcf-analyst", "evals/cases/mrno_v3.yaml", False),
    ("dcf-analyst", ".claude/hooks/guard_writes.py", False),
    ("accounting-explainer", "companies/MRNO/accounting/items.yaml", True),
    ("accounting-explainer", "companies/MRNO/assumptions.yaml", False),
    ("research-agent", "companies/MRNO/research/dossier.yaml", True),
    ("research-agent", "companies/MRNO/research/raw/doc-004.txt", True),
    ("research-agent", "companies/MRNO/research/notes.py", False),
    ("dcf-reviewer", "companies/MRNO/runs/20261125T1/review.yaml", True),
    ("dcf-reviewer", "companies/MRNO/runs/20261125T1/outputs.json", False),
])
def test_scopes(tmp_path, role, path, ok):
    assert denied(call("guard_writes.py", write(path, tmp_path), role, project=tmp_path)) != ok


def test_outside_project_and_traversal(tmp_path):
    p = {"tool_name": "Write", "cwd": str(tmp_path),
         "tool_input": {"file_path": str(tmp_path / "companies/MRNO/../../../evil.yaml")}}
    assert denied(call("guard_writes.py", p, "dcf-analyst", project=tmp_path))


def test_unknown_path_key_fails_closed(tmp_path):
    p = {"tool_name": "MultiEdit", "cwd": str(tmp_path), "tool_input": {"target": "x"}}
    assert denied(call("guard_writes.py", p, "dcf-analyst", project=tmp_path))


def test_subagent_call_uses_subagent_scope(tmp_path):
    p = write("companies/MRNO/accounting/items.yaml", tmp_path, agent_type="accounting-explainer")
    assert not denied(call("guard_writes.py", p, "dcf-analyst", project=tmp_path))


def test_relative_path(tmp_path):
    p = {"tool_name": "Edit", "cwd": str(tmp_path),
         "tool_input": {"file_path": "companies/MRNO/assumptions.yaml"}}
    assert not denied(call("guard_writes.py", p, "dcf-analyst", project=tmp_path))


# ---------------------------------------------------------------- bash guard


@pytest.mark.parametrize("cmd,ok", [
    ("python -m src.run companies/MRNO", True),
    ("python -m src.report companies/MRNO", True),
    ("python -m src.sensitivity companies/MRNO", True),
    ("python -m src.scenarios companies/MRNO", True),
    ("python -m src.montecarlo companies/MRNO", True),
    ('python -m src.tools.filings find companies/MRNO/raw/20-F_2025.txt "tax losses"', True),
    ("cat companies/MRNO/runs/LATEST && ls companies/MRNO/runs", True),
    ("grep -n debt companies/MRNO/assumptions.yaml | head -5", True),
    ("git diff companies/MRNO/assumptions.yaml", True),
    ("echo hi > companies/MRNO/report.md", False),
    ("cat x | tee companies/MRNO/report.md", False),
    ("sed -i s/a/b/ companies/MRNO/runs/X/outputs.json", False),
    ("rm -rf companies/MRNO/runs", False),
    ("python -c \"open('src/model/dcf.py','w')\"", False),
    ("python evals/build_reference_cases.py", False),
    ("curl https://example.com", False),
    ("ls $(rm x)", False),
    ("find . -name '*.json' -delete", False),
])
def test_bash_allowlist(cmd, ok):
    out = call("guard_bash.py", {"tool_name": "Bash", "tool_input": {"command": cmd}}, "dcf-analyst")
    assert denied(out) != ok


def test_bash_unknown_role():
    assert denied(call("guard_bash.py", {"tool_input": {"command": "ls"}}, "dcf-reviewer"))


# ---------------------------------------------------------------- stop gate


def company(tmp_path, passed=True, review=None, template=False, report=False, questions=False):
    root = tmp_path / "companies" / "TST"
    run = root / "runs" / "R1"
    run.mkdir(parents=True)
    (root / "assumptions.yaml").write_text("x: 1")
    time.sleep(0.02)
    (run / "manifest.json").write_text(json.dumps({"passed": passed}))
    (root / "runs" / "LATEST").write_text("R1")
    if review is not None:
        (run / "review.yaml").write_text(yaml.safe_dump({"findings": review}))
    if template:
        (root / "report.template.md").write_text("{{enterprise_value}}")
    time.sleep(0.02)
    if report:
        (root / "report.md").write_text("1,000.0")
    if questions:
        (root / "OPEN_QUESTIONS.md").write_text("Need the bond price.")
    return root


def gate(tmp_path):
    return call("stop_gate.py", {"hook_event_name": "Stop", "cwd": str(tmp_path)}, project=tmp_path)


def test_gate_allows_finished_work(tmp_path):
    company(tmp_path, review=[], template=True, report=True)
    assert gate(tmp_path) is None


def test_gate_blocks_stale_run(tmp_path):
    root = company(tmp_path)
    time.sleep(0.02)
    (root / "assumptions.yaml").write_text("x: 2")
    assert "changed after run" in gate(tmp_path)["reason"]


def test_gate_blocks_failed_run_unless_questions(tmp_path):
    company(tmp_path, passed=False)
    assert "failed validation" in gate(tmp_path)["reason"]
    (tmp_path / "companies/TST/OPEN_QUESTIONS.md").write_text("Need the NOL balance.")
    assert gate(tmp_path) is None


def test_gate_requires_review_and_report(tmp_path):
    company(tmp_path, template=True)
    assert "no review" in gate(tmp_path)["reason"]


def test_gate_blocks_open_high_findings(tmp_path):
    company(tmp_path, template=True, report=True,
            review=[{"id": "rev-001", "severity": "high", "status": "open"}])
    assert "rev-001" in gate(tmp_path)["reason"]


def test_gate_blocks_stale_report(tmp_path):
    company(tmp_path, template=True, review=[])
    assert "report.md" in gate(tmp_path)["reason"]
