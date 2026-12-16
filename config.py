"""
config.py
=========
All the "settings" for this project live in this one file.

Why keep a separate config file?
    If we ever want to change WHAT data we pull (different cancers, a different
    start date, more trials), we change it HERE and nowhere else. Every other
    file just reads these values. That is what "modular" means: one job per file.

Nothing in here does any real work yet. These are just the decisions we made,
written down so the code (and a human) can read them.
"""

from pathlib import Path


# ---------------------------------------------------------------------------
# 1. WHAT TRIALS ARE WE STUDYING?  (our "scope")
# ---------------------------------------------------------------------------
# We deliberately keep the dataset small so we can check our answers by hand.
# In plain English, our scope is:
#
#   "Interventional Phase 2 and 3 trials for breast or pancreatic cancer
#    that started in 2020 or later."  (~2,900 trials)

CANCERS = ["breast cancer", "pancreatic cancer"]  # the conditions we care about
START_DATE = "2020-01-01"                          # keep trials that started on/after this
PHASES = ["PHASE2", "PHASE3"]                      # skip Phase 1 / early studies
STUDY_TYPE = "INTERVENTIONAL"                       # a treatment is actually being tested


# ---------------------------------------------------------------------------
# 2. WHERE DOES THE DATA GO?
# ---------------------------------------------------------------------------
# PROJECT_ROOT is the Lanster folder (the folder this file sits in).
# Everything else is built relative to it, so the paths work on any computer.

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"                 # untouched JSON straight from the API
DATABASE_PATH = DATA_DIR / "trials.db"     # our SQLite database (built from the raw JSON)


# ---------------------------------------------------------------------------
# 3. THE DATA SOURCE  (ClinicalTrials.gov API v2 — public, no key needed)
# ---------------------------------------------------------------------------
API_URL = "https://clinicaltrials.gov/api/v2/studies"
PAGE_SIZE = 100   # how many trials to ask for per request (the API allows up to 1000)


# ---------------------------------------------------------------------------
# 4. A SMALL HELPER: turn the settings above into the API's own filter language
# ---------------------------------------------------------------------------
# ClinicalTrials.gov expects filters written in its own mini-language, e.g.
#     AREA[StartDate]RANGE[2020-01-01,MAX]
# We build those strings here, once, so the ingestion code never has to.

def build_condition_query():
    """Join the cancers with OR -> 'breast cancer OR pancreatic cancer'."""
    return " OR ".join(CANCERS)


def build_advanced_filter():
    """
    Combine our date, study-type and phase rules into one filter string.
    'AND' means all of the rules must be true for a trial to be kept.
    """
    date_rule = f"AREA[StartDate]RANGE[{START_DATE},MAX]"
    type_rule = f"AREA[StudyType]{STUDY_TYPE}"
    phase_rule = "(" + " OR ".join(f"AREA[Phase]{phase}" for phase in PHASES) + ")"
    return f"{date_rule} AND {type_rule} AND {phase_rule}"


# Running `python config.py` prints the scope so you can eyeball it.
if __name__ == "__main__":
    print("Condition query :", build_condition_query())
    print("Advanced filter :", build_advanced_filter())
    print("Database path   :", DATABASE_PATH)
