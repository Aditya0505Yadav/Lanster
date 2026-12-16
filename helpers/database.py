"""
helpers/database.py
===================
Job: turn the raw trial JSON into a tidy table and save it as a SQLite file.

The API gives each trial as a deeply nested blob with dozens of fields we do
not need. So we "flatten" each trial down to the handful of fields we care
about, stack those rows into a table, and write the table to data/trials.db.
"""

import sqlite3

import pandas as pd

import config


def _get(blob, path, default=None):
    """
    Safely dig into nested dictionaries without crashing on missing keys.

    path : a list of keys to follow, e.g.
           ["protocolSection", "statusModule", "overallStatus"]
    If any key along the way is missing, return `default` instead of erroring.
    """
    current = blob
    for key in path:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    return current


def flatten_trial(study):
    """
    Pull the fields we want out of ONE raw trial.
    returns : a plain, flat dictionary — one row of our table.
    """
    base = ["protocolSection"]

    # A few fields arrive as lists; we grab them first, then join to text.
    phases = _get(study, base + ["designModule", "phases"], default=[])
    conditions = _get(study, base + ["conditionsModule", "conditions"], default=[])
    interventions = _get(study, base + ["armsInterventionsModule", "interventions"], default=[])
    intervention_names = [item.get("name", "") for item in interventions]

    return {
        "nct_id":        _get(study, base + ["identificationModule", "nctId"]),
        "title":         _get(study, base + ["identificationModule", "briefTitle"]),
        "status":        _get(study, base + ["statusModule", "overallStatus"]),
        "phase":         ", ".join(phases),                 # ["PHASE2"] -> "PHASE2"
        "study_type":    _get(study, base + ["designModule", "studyType"]),
        "start_date":    _get(study, base + ["statusModule", "startDateStruct", "date"]),
        "sponsor":       _get(study, base + ["sponsorCollaboratorsModule", "leadSponsor", "name"]),
        "enrollment":    _get(study, base + ["designModule", "enrollmentInfo", "count"]),
        "conditions":    ", ".join(conditions),
        "interventions": ", ".join(intervention_names),
        "summary":       _get(study, base + ["descriptionModule", "briefSummary"]),
    }


def build_dataframe(studies):
    """Flatten every trial and stack the rows into one pandas table (DataFrame)."""
    rows = [flatten_trial(study) for study in studies]
    return pd.DataFrame(rows)


def save_to_sqlite(dataframe):
    """
    Write the table to data/trials.db, replacing any previous copy.
    Creates the data/ folder first if it does not exist yet.
    """
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(config.DATABASE_PATH)
    dataframe.to_sql("trials", connection, if_exists="replace", index=False)
    connection.close()


def describe_table(dataframe):
    """
    Print a quick 'health check' so we can see where the data is messy.
    (Real-world data always has gaps — the interview will ask what they were.)
    """
    missing_date = (dataframe["start_date"].isna() | (dataframe["start_date"] == "")).sum()
    missing_summary = (dataframe["summary"].isna() | (dataframe["summary"] == "")).sum()
    print(f"   rows:                {len(dataframe)}")
    print(f"   missing start_date:  {missing_date}")
    print(f"   missing summary:     {missing_summary}")
    print(f"   phase combinations:  {dataframe['phase'].value_counts().to_dict()}")
