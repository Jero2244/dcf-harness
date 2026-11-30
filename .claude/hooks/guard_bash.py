"""PreToolUse hook for Bash: the analyst runs harness commands and read-only commands only.

Usage (agent frontmatter):  python "${CLAUDE_PROJECT_DIR}/.claude/hooks/guard_bash.py" dcf-analyst

Each segment of the command (split on |, &&, ||, ;) must match the allowlist.
Redirection, command substitution and write commands are refused, so Bash
cannot be used to get around guard_writes.py. This is a guard rail for an
agent following the rules, not a sandbox against a hostile process.
"""

from __future__ import annotations

import json
import re
import sys

HARNESS = r"python3? -m src\.(run|report|sensitivity|scenarios|montecarlo|history|beta|validate|tools\.filings|model\.dcf)\b"
READ_ONLY = (r"(ls|cat|head|tail|wc|grep|rg|find|pwd|echo|sort|uniq|cut|diff|file|stat)\b"
             r"|sed -n\b|git (status|log|diff|show|rev-parse)\b|cd\b")
FORBIDDEN = re.compile(r">|`|\$\(|\btee\b|\brm\b|\bmv\b|\bcp\b|sed\s+-i|\bchmod\b|\btouch\b"
                       r"|\bmkdir\b|-exec\b|-delete\b|\bcurl\b|\bwget\b|python3? -c\b")
ALLOW = {"dcf-analyst": re.compile(rf"\s*({HARNESS}|{READ_ONLY})")}


def decide(command: str, role: str) -> tuple[bool, str]:
    if role not in ALLOW:
        return False, f"role '{role}' has no Bash access"
    if FORBIDDEN.search(command):
        return False, ("redirection, command substitution and write/network commands are not "
                       "allowed; edit files with the Write/Edit tools within your scope")
    for seg in re.split(r"\|\||&&|\||;", command):
        if seg.strip() and not ALLOW[role].match(seg):
            return False, (f"'{seg.strip()[:80]}' is not an allowed command. Allowed: "
                           "python -m src.run|report|sensitivity|scenarios|montecarlo|history|beta|validate|tools.filings|model.dcf, "
                           "and read-only commands (ls, cat, grep, head, sed -n, git status/diff/log)")
    return True, ""


def main() -> int:
    role = sys.argv[1] if len(sys.argv) > 1 else ""
    data = json.load(sys.stdin)
    ok, reason = decide((data.get("tool_input") or {}).get("command", ""), role)
    if not ok:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
