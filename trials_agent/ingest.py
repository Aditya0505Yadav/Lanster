"""
Ingestion: download the trials from ClinicalTrials.gov and build the SQLite DB.

This is the notebook's Step 1 and Step 2 as a script, so the data can be
rebuilt without opening the notebook:

    python -m trials_agent.ingest

Scope (documented, this is our call): interventional Phase 2 and Phase 3
trials for breast OR pancreatic cancer, started 2020 or later. About 2,900
trials. Ingestion is kept deliberately simple -- it is not what the challenge
is assessing.
"""
import json
import sqlite3
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "trials_raw.json"
DB = DATA / "trials.db"

URL = "https://clinicaltrials.gov/api/v2/studies"
PARAMS = {
    "query.cond": "breast cancer OR pancreatic cancer",
    "filter.advanced": "AREA[StartDate]RANGE[2020-01-01,MAX] AND AREA[StudyType]INTERVENTIONAL AND (AREA[Phase]PHASE2 OR AREA[Phase]PHASE3)",
    "pageSize": 1000,
    "format": "json",
}


def download_trials():
    """Page through the API and return every trial (no key needed)."""
    all_trials, token = [], None
    while True:
        params = dict(PARAMS)
        if token:
            params["pageToken"] = token
        data = requests.get(URL, params=params).json()
        all_trials += data["studies"]
        token = data.get("nextPageToken")
        print("fetched:", len(data["studies"]), "| total:", len(all_trials))
        if not token:
            break
    return all_trials


def flatten(trial):
    """Keep only the eight fields we need from one trial's nested JSON."""
    p = trial.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    status = p.get("statusModule", {})
    design = p.get("designModule", {})
    conditions = p.get("conditionsModule", {})
    sponsor = p.get("sponsorCollaboratorsModule", {})
    description = p.get("descriptionModule", {})
    return {
        "nct_id": ident.get("nctId"),
        "title": ident.get("briefTitle"),
        "status": status.get("overallStatus"),
        "phase": ", ".join(design.get("phases", [])),
        "start_date": status.get("startDateStruct", {}).get("date"),
        "sponsor": sponsor.get("leadSponsor", {}).get("name"),
        "conditions": ", ".join(conditions.get("conditions", [])),
        "summary": description.get("briefSummary"),
    }


def build_db(all_trials):
    """Flatten the trials and write them into data/trials.db."""
    import pandas as pd
    rows = [flatten(t) for t in all_trials]
    df = pd.DataFrame(rows)
    conn = sqlite3.connect(str(DB))
    df.to_sql("trials", conn, if_exists="replace", index=False)
    conn.close()
    return len(df)


def main():
    DATA.mkdir(exist_ok=True)
    all_trials = download_trials()
    RAW.write_text(json.dumps(all_trials))
    print("saved raw JSON to", RAW)
    n = build_db(all_trials)
    print(f"saved {n} rows to {DB}")


if __name__ == "__main__":
    main()
