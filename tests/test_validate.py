"""Unit tests for the citation check. Offline."""
from trials_agent.validate import validate

TRIALS = [{"nct_id": "NCT111"}, {"nct_id": "NCT222"}]


def test_invented_id_is_flagged():
    out = validate("See NCT111 and NCT999.", TRIALS)
    assert "warning" in out
    assert "NCT999" in out.split("[warning:")[1]


def test_real_ids_pass_clean():
    out = validate("See NCT111 and NCT222.", TRIALS)
    assert "warning" not in out


def test_no_citations_passes_clean():
    out = validate("There are no matching trials.", TRIALS)
    assert out == "There are no matching trials."
