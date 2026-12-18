"""
trials_agent - the clinical-trials question-answering agent.

This is the same code that is built step by step in the notebook
("Full workflow- whitebox AI.ipynb"), packaged as importable modules so it
can be imported and unit-tested. The notebook is the narrative; this is the
same logic in files.

Layout:
    tools.py     the two tools Claude can call (SQL filter + text search) + the guardrail
    validate.py  the citation check
    agent.py     the tool-calling loop (the orchestration)
    ingest.py    download the trials and build the SQLite database
"""

from .tools import run_structured, run_exploratory, check, CANCERS, PHASES, STATUSES, FIELDS
from .validate import validate
from .agent import ask, run_tool, TOOLS, AGENT_SYSTEM, MODEL

__all__ = [
    "run_structured", "run_exploratory", "check",
    "validate", "ask", "run_tool",
    "TOOLS", "AGENT_SYSTEM", "MODEL",
    "CANCERS", "PHASES", "STATUSES", "FIELDS",
]
