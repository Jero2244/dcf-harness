"""Schema for companies/<TICKER>/runs/<ts>/review.yaml (dcf-reviewer output).

The loop stops when no finding has severity `high` and status `open`,
or when the round limit is reached.
"""

from __future__ import annotations

from enum import Enum

from pydantic import Field, model_validator

from .common import FileMeta, Strict, unique_ids


class Severity(str, Enum):
    HIGH = "high"      # changes value per share by more than ~10%, or breaks consistency
    MEDIUM = "medium"  # weakly supported assumption
    LOW = "low"        # presentation, missing rationale detail


class FindingType(str, Enum):
    CONSISTENCY = "consistency"          # nominal/real, currency, leases, SBC, tax
    HISTORY = "history"                  # assumption far from history without reason
    NORMALIZATION = "normalization"      # one-off item left in, or recurring item removed
    TERMINAL = "terminal"                # g vs WACC, RONIC, TV share
    WACC = "wacc"
    BRIDGE = "bridge"                    # net debt, minorities, shares
    PROVENANCE = "provenance"            # weak or wrong source
    RESEARCH_CONFLICT = "research_conflict"  # contradicts a research fact


class FindingStatus(str, Enum):
    OPEN = "open"
    RESOLVED = "resolved"    # set by the main agent after a fix, with a note
    REJECTED = "rejected"    # main agent disagrees; justification required


class Finding(Strict):
    id: str = Field(pattern=r"^rev-\d{3}$")
    severity: Severity
    type: FindingType
    field: str                       # dotted path in assumptions.yaml, e.g. "forecast.ebit_margin"
    claim: str = Field(min_length=10)
    evidence: list[str] = Field(min_length=1)  # sources: derived:, accounting:, research:, filing:
    suggested_test: str = ""         # e.g. "run sensitivity on ebit_margin +/- 2pp"
    status: FindingStatus = FindingStatus.OPEN
    response: str = ""               # main agent's note when resolved or rejected


class Review(Strict):
    meta: FileMeta
    round: int = Field(ge=1)
    run_id: str
    findings: list[Finding]

    def blocking(self) -> list[Finding]:
        return [f for f in self.findings
                if f.severity is Severity.HIGH and f.status is FindingStatus.OPEN]

    @model_validator(mode="after")
    def _checks(self) -> "Review":
        unique_ids(self.findings)
        for f in self.findings:
            if f.status is FindingStatus.REJECTED and len(f.response) < 20:
                raise ValueError(f"{f.id}: a rejected finding needs a real justification")
        return self
