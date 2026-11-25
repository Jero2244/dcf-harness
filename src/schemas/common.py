"""Shared building blocks for every schema in the harness.

Rule: every number that enters the model carries a source. A source is a
string with a prefix that the validator knows how to resolve:

    filing:<file> p.<n>         page in companies/<T>/raw/ (pdf/htm/txt; p.12 or p.F-41)
    data:<key>                  key in a cached data pull
    accounting:<acc-NNN>        item in accounting/items.yaml
    research:<fact-NNN>         fact in research/dossier.yaml
    derived:<history key>       key in history.json
    judgment:<who>              analyst judgment; rationale must carry the argument
"""

from __future__ import annotations

import re
from datetime import date
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

SOURCE_PATTERN = re.compile(
    r"^(filing:\S+\.(pdf|htm|html|txt) p\.(F-)?\d+(-(F-)?\d+)?"
    r"|data:\S+"
    r"|accounting:acc-\d{3}"
    r"|research:(fact|drv|doc)-\d{3}"
    r"|derived:\S+"
    r"|judgment:\S+)"
    r"( \+ .+)?$"
)


class Strict(BaseModel):
    """Base model: unknown fields are errors, not silently dropped."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Framework(str, Enum):
    US_GAAP = "US_GAAP"
    IFRS = "IFRS"
    IFRS_IAS29 = "IFRS_IAS29"  # IFRS with hyperinflation restatement (e.g. Argentina)


class Quote(Strict):
    """A verbatim quote with the place where it can be found.

    The validator searches the extracted page text for `quote`.
    Keep quotes short (one sentence) so the match is exact.
    """

    source: str
    quote: str = Field(min_length=8, max_length=400)

    @field_validator("source")
    @classmethod
    def _source_format(cls, v: str) -> str:
        if not SOURCE_PATTERN.match(v):
            raise ValueError(
                f"source '{v}' has no known prefix "
                "(filing:, data:, accounting:, research:, derived:, judgment:)"
            )
        return v


class FileMeta(Strict):
    """Header that every agent output file carries."""

    ticker: str = Field(pattern=r"^[A-Z0-9.\-]{1,12}$")
    as_of: date
    generated_by: str  # agent name
    generated_at: date

    @field_validator("generated_at")
    @classmethod
    def _not_in_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("generated_at is in the future")
        return v


def unique_ids(items: list, attr: str = "id") -> None:
    """Raise if two items share an id."""
    seen: set[str] = set()
    for it in items:
        key = getattr(it, attr)
        if key in seen:
            raise ValueError(f"duplicate id: {key}")
        seen.add(key)
