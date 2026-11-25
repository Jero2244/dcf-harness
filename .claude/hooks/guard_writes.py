"""PreToolUse hook for Write/Edit/MultiEdit/NotebookEdit: each role writes only its own files.

Usage (agent frontmatter):  python "${CLAUDE_PROJECT_DIR}/.claude/hooks/guard_writes.py" <role>

The role comes from the argument, so the hook does not depend on agent_type in
the hook input. If the input names a different known role (a subagent's call
seen by the parent's hook), that role's scope is used. Unknown path keys or
paths outside the project fail closed.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

SCOPES: dict[str, list[str]] = {
    "dcf-analyst": [
        r"companies/[^/]+/assumptions\.yaml",
        r"companies/[^/]+/report\.template\.md",
        r"companies/[^/]+/OPEN_QUESTIONS\.md",
        r"companies/[^/]+/notes/[^/]+\.md",
        r"playbook/lessons/proposed/[^/]+\.yaml",
    ],
    "accounting-explainer": [r"companies/[^/]+/accounting/items\.yaml"],
    "research-agent": [r"companies/[^/]+/research/(dossier\.yaml|raw/doc-\d{3}\.[a-z]{2,4})"],
    "dcf-reviewer": [r"companies/[^/]+/runs/[^/]+/review\.yaml"],
}
WHY = {
    "dcf-analyst": "the analyst edits only assumptions.yaml, report.template.md, OPEN_QUESTIONS.md, "
                   "notes/*.md and proposed lessons. Runs and report.md are written by "
                   "`python -m src.run` and `python -m src.report`.",
}
PATH_KEYS = ("file_path", "notebook_path", "path")


def decide(data: dict, role: str, project: Path) -> tuple[bool, str]:
    other = data.get("agent_type")
    if other in SCOPES and other != role:
        role = other
    if role not in SCOPES:
        return False, f"unknown role '{role}'"
    ti = data.get("tool_input") or {}
    raw = next((ti[k] for k in PATH_KEYS if ti.get(k)), None)
    if raw is None:
        return False, f"cannot find the target path in {sorted(ti)}; blocked to be safe"
    p = Path(raw)
    if not p.is_absolute():
        p = Path(data.get("cwd") or project) / p
    try:
        rel = p.resolve().relative_to(project.resolve())
    except ValueError:
        return False, f"{raw} is outside the project"
    rel_s = rel.as_posix()
    if any(re.fullmatch(rx, rel_s, flags=re.IGNORECASE) for rx in SCOPES[role]):
        return True, ""
    return False, f"{role} may not write {rel_s}: " + WHY.get(role, "outside this role's files: "
                                                             + ", ".join(SCOPES[role]))


def main() -> int:
    role = sys.argv[1] if len(sys.argv) > 1 else ""
    data = json.load(sys.stdin)
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    ok, reason = decide(data, role, project)
    if not ok:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
