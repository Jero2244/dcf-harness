from copy import deepcopy
from datetime import date

import pytest
from pydantic import ValidationError

from src.schemas import AccountingFile, Dossier, Review, check_standard_refs, load_standards_index

META = {"ticker": "EXA", "as_of": date(2026, 11, 20), "generated_by": "test",
        "generated_at": date(2026, 11, 25)}


# ---------------------------------------------------------------- accounting

ACC_ITEM = {
    "id": "acc-001",
    "flag_id": "flag-004",
    "line": "Impairment of goodwill",
    "year": 2025,
    "amount": -412.0,
    "cause": "mixed",
    "status": "explained",
    "filing_quote": {"source": "filing:10-K_2025.pdf p.74",
                     "quote": "fair value of the reporting unit was below its carrying amount"},
    "standard": {"ref": "ASC 350-20-35",
                 "summary": "Goodwill tested at reporting-unit level; excess written off."},
    "explanation": "Lower forecasts reduced fair value. Non-cash.",
    "valuation_impact": {"adjust": "ebit", "amount": 412.0, "years": [2025],
                         "recurring": False, "note": "exclude from margin history"},
}


def acc_file(**item_overrides):
    item = {**deepcopy(ACC_ITEM), **item_overrides}
    return {"meta": META, "framework": "US_GAAP", "items": [item]}


def test_accounting_valid():
    af = AccountingFile.model_validate(acc_file())
    assert check_standard_refs(af, load_standards_index()) == []


def test_explained_item_needs_filing_quote():
    with pytest.raises(ValidationError, match="filing_quote"):
        AccountingFile.model_validate(acc_file(filing_quote=None))


def test_rule_cause_needs_standard():
    with pytest.raises(ValidationError, match="standard reference"):
        AccountingFile.model_validate(acc_file(standard=None))


def test_unexplained_item_cannot_adjust_valuation():
    with pytest.raises(ValidationError, match="unexplained"):
        AccountingFile.model_validate(acc_file(status="unexplained"))


def test_ifrs_ref_rejected_in_us_gaap_file():
    data = acc_file(standard={"ref": "IAS 36.59", "summary": "Impairment of assets test."})
    with pytest.raises(ValidationError, match="not a valid US_GAAP"):
        AccountingFile.model_validate(data)


def test_topic_not_in_index_is_reported():
    data = acc_file(standard={"ref": "ASC 999-10", "summary": "A topic that does not exist."})
    af = AccountingFile.model_validate(data)
    assert check_standard_refs(af, load_standards_index())


def test_bad_source_prefix_rejected():
    data = acc_file(filing_quote={"source": "some website", "quote": "a long enough quote"})
    with pytest.raises(ValidationError, match="no known prefix"):
        AccountingFile.model_validate(data)


def test_unknown_field_rejected():
    with pytest.raises(ValidationError):
        AccountingFile.model_validate(acc_file(confidence=0.9))


# ---------------------------------------------------------------- research

def dossier(**overrides):
    base = {
        "meta": META,
        "documents": [{
            "id": "doc-001", "kind": "filing", "title": "10-K 2025", "publisher": "Example",
            "published": date(2026, 2, 14), "retrieved": date(2026, 11, 25),
            "local_path": "research/raw/doc-001.txt",
        }],
        "facts": [{
            "id": "fact-001", "category": "guidance",
            "claim": "Management guides capacity growth of 4-6%.",
            "doc_ids": ["doc-001"], "quote": "capacity to grow 4 to 6 percent",
            "relevance": "forecast.revenue.growth year 1",
        }],
        "opinions": [{
            "id": "op-001", "kind": "target_price", "doc_id": "doc-001",
            "issuer": "Broker", "date": date(2026, 3, 1), "value": "45 USD",
        }],
    }
    base.update(overrides)
    return base


def test_dossier_valid_and_facts_only_hides_opinions():
    d = Dossier.model_validate(dossier())
    assert "opinions" not in d.facts_only()


def test_document_after_as_of_rejected():
    data = dossier()
    data["documents"][0]["published"] = date(2026, 11, 21)
    with pytest.raises(ValidationError, match="after as_of"):
        Dossier.model_validate(data)


def test_fact_with_unknown_document_rejected():
    data = dossier()
    data["facts"][0]["doc_ids"] = ["doc-999"]
    with pytest.raises(ValidationError, match="unknown document"):
        Dossier.model_validate(data)


def test_duplicate_ids_rejected():
    data = dossier()
    data["facts"].append(deepcopy(data["facts"][0]))
    with pytest.raises(ValidationError, match="duplicate id"):
        Dossier.model_validate(data)


# ---------------------------------------------------------------- review

FINDING = {
    "id": "rev-001", "severity": "high", "type": "terminal", "field": "terminal.growth",
    "claim": "Terminal growth exceeds long-run nominal GDP in USD.",
    "evidence": ["research:fact-001"],
}


def test_review_blocking():
    r = Review.model_validate({"meta": META, "round": 1, "run_id": "20261125T1500",
                               "findings": [FINDING]})
    assert [f.id for f in r.blocking()] == ["rev-001"]


def test_rejected_finding_needs_justification():
    bad = {**FINDING, "status": "rejected", "response": "disagree"}
    with pytest.raises(ValidationError, match="justification"):
        Review.model_validate({"meta": META, "round": 1, "run_id": "x", "findings": [bad]})
