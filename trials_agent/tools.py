"""
The two tools the agent can call, plus the guardrail.

query_trials -> run_structured(): counts / filters trials with safe, parameterized SQL.
search_trials -> run_exploratory(): finds trials by keyword text search.

The guardrail (check) is the important part for the "text-to-SQL" requirement:
the model never writes SQL. It sends simple fields, we validate every one of
them against a fixed allow-list, and only then build a parameterized query.
A bad value is an ERROR that goes back to the model, never a silently dropped
filter (dropping status="Recruiting" would turn "242 recruiting" into "679 all").
"""
import sqlite3
from datetime import date
from pathlib import Path

# data/trials.db sits next to this package, so the tools work from any directory.
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "trials.db"

# Allow-lists: the ONLY values we ever let reach the database.
PHASES = {"PHASE2", "PHASE3"}
STATUSES = {"RECRUITING", "COMPLETED", "TERMINATED", "ACTIVE_NOT_RECRUITING",
            "NOT_YET_RECRUITING", "WITHDRAWN", "SUSPENDED", "UNKNOWN",
            "ENROLLING_BY_INVITATION"}
CANCERS = {"breast": "%breast%", "pancreatic": "%pancrea%"}
FIELDS = {"cancer_type", "phase", "status", "keyword", "sponsor", "started_from", "started_to"}


def check(args):
    """Reject anything that is not on the allow-list. A bad value must raise."""
    for field in args:
        if field not in FIELDS:
            raise ValueError(f"unknown filter: {field}")
    if args.get("cancer_type") not in CANCERS:
        raise ValueError("cancer_type must be breast or pancreatic")
    if "phase" in args and args["phase"] not in PHASES:
        raise ValueError(f"phase must be one of {sorted(PHASES)}")
    if "status" in args and args["status"] not in STATUSES:
        raise ValueError(f"status must be one of {sorted(STATUSES)}")
    for field in ("started_from", "started_to"):
        if field in args:
            date.fromisoformat(args[field])      # raises ValueError if not YYYY-MM-DD


def run_structured(args, db_path=DB_PATH):
    """Build a WHERE clause from validated fields only, then run it."""
    check(args)
    where, values = [], []

    where.append("conditions LIKE ?")
    values.append(CANCERS[args["cancer_type"]])

    if "phase" in args:
        where.append("phase LIKE ?")
        values.append("%" + args["phase"] + "%")      # phase can be combined, e.g. "PHASE1, PHASE2"

    if "status" in args:
        where.append("status = ?")
        values.append(args["status"])

    if "keyword" in args:
        # searched in title + summary + conditions; "-" and " " are treated the same
        where.append("REPLACE(COALESCE(title,'') || ' ' || COALESCE(summary,'') || ' ' || COALESCE(conditions,''), '-', ' ') LIKE ?")
        values.append("%" + args["keyword"].replace("-", " ") + "%")

    if "sponsor" in args:
        where.append("sponsor LIKE ?")
        values.append("%" + args["sponsor"] + "%")

    # some start dates are only "2024-05", so we compare by month
    if "started_from" in args:
        where.append("SUBSTR(start_date, 1, 7) >= ?")
        values.append(args["started_from"][:7])
    if "started_to" in args:
        where.append("SUBSTR(start_date, 1, 7) <= ?")
        values.append(args["started_to"][:7])

    sql = "SELECT nct_id, title, status, phase, sponsor, start_date FROM trials WHERE " + " AND ".join(where)

    conn = sqlite3.connect(str(db_path))
    rows = conn.execute(sql, values).fetchall()       # values are BOUND, never concatenated
    conn.close()

    cols = ["nct_id", "title", "status", "phase", "sponsor", "start_date"]
    return [dict(zip(cols, row)) for row in rows]


def run_exploratory(args, limit=15, db_path=DB_PATH):
    """Rank the in-scope trials by how many keywords appear in their text."""
    if args.get("cancer_type") not in CANCERS:
        raise ValueError("cancer_type must be breast or pancreatic")

    conn = sqlite3.connect(str(db_path))
    rows = conn.execute(
        "SELECT nct_id, title, summary FROM trials WHERE conditions LIKE ?",
        (CANCERS[args["cancer_type"]],),
    ).fetchall()
    conn.close()

    keywords = [k.lower().replace("-", " ") for k in args.get("keywords", [])]

    scored = []
    for nct_id, title, summary in rows:
        text = ((title or "") + " " + (summary or "")).lower().replace("-", " ")
        score = sum(1 for k in keywords if k in text)
        if score > 0:                                 # no hits = not a match, don't return it
            scored.append((score, {"nct_id": nct_id, "title": title, "summary": summary}))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [trial for _, trial in scored[:limit]]
