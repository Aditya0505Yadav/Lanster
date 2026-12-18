"""
Unit tests for the tools and the guardrail. All offline (no API key, no network).
They run against the committed data/trials.db.
"""
import sqlite3

import pytest

from trials_agent.tools import run_structured, run_exploratory, check, DB_PATH


def test_known_count_is_242():
    # The notebook's headline example. Pins the SQL behaviour to a known number.
    rows = run_structured({"cancer_type": "pancreatic", "phase": "PHASE2", "status": "RECRUITING"})
    assert len(rows) == 242


def test_combined_phase_is_counted():
    # Phase is matched with LIKE, so "PHASE1, PHASE2" trials count as PHASE2.
    rows = run_structured({"cancer_type": "pancreatic", "phase": "PHASE2", "status": "RECRUITING"})
    assert any("PHASE1, PHASE2" == r["phase"] for r in rows)


@pytest.mark.parametrize("bad", [
    {"cancer_type": "lung"},                                  # not in scope
    {"cancer_type": "breast", "phase": "PHASE1"},             # phase not allowed
    {"cancer_type": "breast", "status": "Recruiting"},        # wrong case -> rejected, not silently dropped
    {"cancer_type": "breast", "status": "FINISHED"},          # invented status
    {"cancer_type": "breast", "nonsense": "x"},               # unknown field
    {"cancer_type": "breast", "started_from": "last year"},   # not a date
])
def test_guardrail_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        check(bad)


def test_bad_status_would_have_changed_the_count():
    # The point of raising instead of dropping: a dropped status turns
    # "242 recruiting" into "all 679", a quietly wrong answer.
    good = len(run_structured({"cancer_type": "pancreatic", "phase": "PHASE2", "status": "RECRUITING"}))
    dropped = len(run_structured({"cancer_type": "pancreatic", "phase": "PHASE2"}))
    assert good != dropped


def test_sql_injection_is_harmless():
    # The keyword is bound as a parameter, so it can never execute as SQL.
    rows = run_structured({"cancer_type": "breast", "keyword": "x'; DROP TABLE trials;--"})
    assert rows == []                                         # nothing matches that literal text
    conn = sqlite3.connect(str(DB_PATH))                      # and the table is still there
    assert conn.execute("SELECT COUNT(*) FROM trials").fetchone()[0] > 0
    conn.close()


def test_keyword_hyphen_and_space_are_the_same():
    a = run_structured({"cancer_type": "breast", "keyword": "triple-negative"})
    b = run_structured({"cancer_type": "breast", "keyword": "triple negative"})
    assert len(a) == len(b) and len(a) > 0


def test_search_returns_only_real_matches():
    hits = run_exploratory({"cancer_type": "breast", "keywords": ["immunotherapy"]})
    assert 0 < len(hits) <= 15
    # every returned trial actually contains the keyword somewhere in its text
    for h in hits:
        text = ((h["title"] or "") + " " + (h["summary"] or "")).lower()
        assert "immunotherapy" in text


def test_search_with_no_match_returns_nothing():
    hits = run_exploratory({"cancer_type": "breast", "keywords": ["zzzz-not-a-real-word-9999"]})
    assert hits == []
