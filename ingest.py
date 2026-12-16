"""
ingest.py
=========
Step 2: download the trials and build our database.

This is the ONE command you run:

    python ingest.py

It does three things, in order:
    1. FETCH  — download every matching trial from ClinicalTrials.gov
    2. SAVE   — keep the untouched JSON in data/raw/ (so we can rebuild later)
    3. BUILD  — flatten the trials into a table and save data/trials.db

The real work lives in helpers/. This file just runs the steps in order, so
the whole flow reads top to bottom like a recipe.
"""

import json

import config
from helpers import api_client, database


def main():
    # 1. FETCH -----------------------------------------------------------------
    print("1. Fetching trials from ClinicalTrials.gov ...")
    print("   scope:", config.build_condition_query(),
          "| Phase 2-3 interventional | since", config.START_DATE)
    studies = api_client.fetch_all_trials()
    print(f"   done: {len(studies)} trials downloaded.\n")

    # 2. SAVE THE RAW JSON -----------------------------------------------------
    # We keep the API's exact response so we can rebuild the database later
    # without downloading again. This file is git-ignored (it can be large).
    print("2. Saving the raw JSON ...")
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = config.RAW_DIR / "trials_raw.json"
    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump(studies, f)
    print(f"   saved to {raw_path}\n")

    # 3. BUILD THE DATABASE ----------------------------------------------------
    print("3. Building the database ...")
    table = database.build_dataframe(studies)
    database.save_to_sqlite(table)
    print(f"   saved {len(table)} rows to {config.DATABASE_PATH}\n")

    # A quick look so you can SEE what we got, and where it is messy.
    print("Preview (first 5 trials):")
    preview_columns = ["nct_id", "phase", "status", "start_date"]
    print(table[preview_columns].head().to_string(index=False))

    print("\nData health check:")
    database.describe_table(table)


if __name__ == "__main__":
    main()
