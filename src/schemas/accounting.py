"""Schema for companies/<TICKER>/accounting/items.yaml.

Written by the accounting-explainer agent. One item per anomaly flag in
history.json. The main agent cites items as `accounting:acc-NNN` in the
`normalizations` section of assumptions.yaml.
"""

from __future__ import annotations

import re
from enum import Enum
from pathlib import Path
from typing import Optional

import yaml
from pydantic import Field, field_validator, model_validator

from .common import FileMeta, Framework, Quote, Strict, unique_ids


class Cause(str, Enum):
    ACCOUNTING_RULE = "accounting_rule"  # the number follows from a standard (e.g. IFRS 16, ASC 718)
    BUSINESS_EVENT = "business_event"    # real economic event (plant fire, contract loss)
    MIXED = "mixed"                      # an event whose measurement depends on a rule (impairment)


class Status(str, Enum):
    EXPLAINED = "explained"
    PARTIAL = "partial"
    UNEXPLAINED = "unexplained"  # allowed and preferred over a guess


class AdjustTarget(str, Enum):
    EBIT = "ebit"
    DA = "da"
    CAPEX = "capex"
    NWC = "nwc"
    TAX = "tax"
    NET_DEBT = "net_debt"
    NON_OPERATING = "non_operating"
    SHARES = "shares"
    NONE = "none"


# Prefix rules: a US GAAP item must cite ASC; an IFRS item must cite IFRS/IAS/IFRIC/SIC.
_REF_PREFIX = {
    Framework.US_GAAP: re.compile(r"^ASC \d{3}(-\d{2}){0,3}$"),
    Framework.IFRS: re.compile(r"^(IFRS \d{1,2}|IAS \d{1,2}|IFRIC \d{1,2}|SIC \d{1,2})(\.\d+[A-Z]?)?$"),
}
_REF_PREFIX[Framework.IFRS_IAS29] = _REF_PREFIX[Framework.IFRS]


class StandardRef(Strict):
    ref: str  # e.g. "ASC 350-20-35" or "IAS 36.59"
    summary: str = Field(min_length=10, max_length=300)  # own words, not copied text


class ValuationImpact(Strict):
    adjust: AdjustTarget
    amount: float = 0.0  # added to the target line in each affected year; same units as the model
    years: list[int] = Field(default_factory=list)
    recurring: bool
    note: str = Field(min_length=5)

    @model_validator(mode="after")
    def _consistent(self) -> "ValuationImpact":
        if self.adjust is AdjustTarget.NONE and self.amount != 0:
            raise ValueError("adjust=none must have amount=0")
        if self.adjust is not AdjustTarget.NONE and not self.years:
            raise ValueError("an adjustment needs the affected years")
        return self


class AccountingItem(Strict):
    id: str = Field(pattern=r"^acc-\d{3}$")
    flag_id: str = Field(pattern=r"^flag-\d{3}$")  # anomaly flag in history.json
    line: str                                      # line item as named in the filing
    year: int
    amount: float
    cause: Cause
    status: Status
    filing_quote: Optional[Quote] = None
    standard: Optional[StandardRef] = None
    explanation: str = Field(min_length=10)
    valuation_impact: ValuationImpact
    open_questions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _evidence(self) -> "AccountingItem":
        if self.status is not Status.UNEXPLAINED and self.filing_quote is None:
            raise ValueError(f"{self.id}: an explained item needs a filing_quote from the notes")
        if self.cause in (Cause.ACCOUNTING_RULE, Cause.MIXED) and self.standard is None:
            raise ValueError(f"{self.id}: cause={self.cause.value} needs a standard reference")
        if self.status is Status.UNEXPLAINED and self.valuation_impact.adjust is not AdjustTarget.NONE:
            raise ValueError(f"{self.id}: do not adjust the valuation for an unexplained item")
        return self


class AccountingFile(Strict):
    meta: FileMeta
    framework: Framework
    items: list[AccountingItem]

    @model_validator(mode="after")
    def _checks(self) -> "AccountingFile":
        unique_ids(self.items)
        pattern = _REF_PREFIX[self.framework]
        for it in self.items:
            if it.standard and not pattern.match(it.standard.ref):
                raise ValueError(
                    f"{it.id}: '{it.standard.ref}' is not a valid {self.framework.value} reference"
                )
            if it.year > self.meta.as_of.year:
                raise ValueError(f"{it.id}: year {it.year} is after as_of")
        return self


# ---------------------------------------------------------------- standards index

def load_standards_index(path: str | Path = "standards/index.yaml") -> dict[str, set[str]]:
    """Return {'US_GAAP': {'ASC 350', ...}, 'IFRS': {'IAS 36', ...}}."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return {fw: {t["ref"] for t in topics} for fw, topics in data.items()}


def topic_of(ref: str) -> str:
    """'ASC 350-20-35' -> 'ASC 350';  'IAS 36.59' -> 'IAS 36'."""
    head = ref.split(".")[0]
    if head.startswith("ASC "):
        return head.split("-")[0]
    return head


def check_standard_refs(af: AccountingFile, index: dict[str, set[str]]) -> list[str]:
    """Return error messages for references whose topic is not in the index."""
    key = "IFRS" if af.framework in (Framework.IFRS, Framework.IFRS_IAS29) else "US_GAAP"
    errors = []
    for it in af.items:
        if it.standard and topic_of(it.standard.ref) not in index.get(key, set()):
            errors.append(f"{it.id}: topic {topic_of(it.standard.ref)} is not in standards/index.yaml")
    return errors
