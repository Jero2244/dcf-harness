"""Schema for companies/<TICKER>/research/dossier.yaml.

Written by the research-agent. Three rules:

1. Look-ahead: every document has a publication date <= meta.as_of.
2. Traceability: every fact and driver points to cached documents.
3. Anchoring: `opinions` (targets, ratings, estimates) are kept apart from
   `facts`. The main agent does not read opinions while it drafts assumptions.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import Field, HttpUrl, model_validator

from .common import FileMeta, Strict, unique_ids


class DocKind(str, Enum):
    FILING = "filing"            # company or peer filing (10-K, 20-F, 8-K, CNV)
    TRANSCRIPT = "transcript"    # earnings call
    PRESS_RELEASE = "press_release"
    NEWS = "news"
    BROKER = "broker"            # sell-side report (check license)
    INDUSTRY = "industry"        # IATA, EIA, trade bodies
    REGULATOR = "regulator"
    MACRO_DATA = "macro_data"    # FRED, BCRA, INDEC series


class Document(Strict):
    id: str = Field(pattern=r"^doc-\d{3}$")
    kind: DocKind
    title: str
    publisher: str
    url: Optional[HttpUrl] = None
    published: date                         # required: undated documents are rejected
    retrieved: date
    local_path: str                         # cached copy in research/raw/
    licensed: bool = False                  # True: do not commit, do not quote at length


class FactCategory(str, Enum):
    GUIDANCE = "guidance"
    CAPACITY = "capacity"
    CONTRACT = "contract"
    PRICING = "pricing"
    REGULATION = "regulation"
    COMPETITION = "competition"
    CAPITAL_ALLOCATION = "capital_allocation"
    MANAGEMENT = "management"
    MACRO = "macro"
    OTHER = "other"


class Numeric(Strict):
    value: float
    unit: str                               # "USD m", "%", "bbl/d", "seats"
    period: Optional[str] = None            # "FY2027", "2026Q3"


class Fact(Strict):
    id: str = Field(pattern=r"^fact-\d{3}$")
    category: FactCategory
    claim: str = Field(min_length=10, max_length=400)  # one checkable statement
    doc_ids: list[str] = Field(min_length=1)
    quote: str = Field(min_length=8, max_length=400)    # verbatim, from the first doc
    numeric: Optional[Numeric] = None
    relevance: str = Field(min_length=10)               # which assumption it informs


class Direction(str, Enum):
    POSITIVE = "positive"   # driver up -> line up
    NEGATIVE = "negative"


class Driver(Strict):
    """An external variable that moves a line of the model (e.g. jet fuel -> opex).

    The agent proposes the link with evidence. `driver_regression` measures it.
    The agent never states a sensitivity number of its own.
    """

    id: str = Field(pattern=r"^drv-\d{3}$")
    name: str                               # "US Gulf Coast jet fuel"
    series: str                             # "fred:DJFUELUSGULF", "bcra:...", "yahoo:CL=F"
    affects: str                            # "fuel_cost", "revenue", "ebit_margin"
    expected_direction: Direction
    exposure_quote: str = Field(min_length=8)  # e.g. "fuel represented 28% of operating expenses"
    doc_ids: list[str] = Field(min_length=1)
    hedging: Optional[str] = None           # hedge ratio / pass-through, with quote in a fact


class OpinionKind(str, Enum):
    TARGET_PRICE = "target_price"
    RATING = "rating"
    ESTIMATE = "estimate"   # consensus revenue/EPS etc.


class Opinion(Strict):
    id: str = Field(pattern=r"^op-\d{3}$")
    kind: OpinionKind
    doc_id: str
    issuer: str
    date: date
    value: str                              # "45.0 USD", "Overweight", "FY27 EPS 3.10"


class Dossier(Strict):
    meta: FileMeta
    documents: list[Document]
    facts: list[Fact]
    drivers: list[Driver] = Field(default_factory=list)
    opinions: list[Opinion] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)  # what the agent looked for and did not find

    @model_validator(mode="after")
    def _checks(self) -> "Dossier":
        for group in (self.documents, self.facts, self.drivers, self.opinions):
            unique_ids(group)

        as_of = self.meta.as_of
        docs = {d.id: d for d in self.documents}

        for d in self.documents:
            if d.published > as_of:
                raise ValueError(f"{d.id}: published {d.published} is after as_of {as_of}")

        for f in self.facts:
            for did in f.doc_ids:
                if did not in docs:
                    raise ValueError(f"{f.id}: unknown document {did}")

        for drv in self.drivers:
            for did in drv.doc_ids:
                if did not in docs:
                    raise ValueError(f"{drv.id}: unknown document {did}")

        for op in self.opinions:
            if op.doc_id not in docs:
                raise ValueError(f"{op.id}: unknown document {op.doc_id}")
            if op.date > as_of:
                raise ValueError(f"{op.id}: dated after as_of")
        return self

    def facts_only(self) -> dict:
        """The view the main agent gets while drafting: no opinions."""
        return self.model_dump(mode="json", exclude={"opinions"})
