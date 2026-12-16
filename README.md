# Lanster — Clinical Trials Q&A Agent

A small agent that answers plain-English questions about oncology clinical
trials, grounded in real data from [ClinicalTrials.gov](https://clinicaltrials.gov),
plus an evaluation harness that measures how often it is right.

Built for the "Agent / AI Engineer" take-home challenge — see
[TAKE_HOME_CHALLENGE.md](TAKE_HOME_CHALLENGE.md).

> **Status:** step 1 of the build (project setup). The agent and evaluation
> are not built yet.

## Scope

To keep the dataset small enough that answers can be checked by hand, this
project is limited to:

> **Interventional Phase 2 and 3 trials for breast or pancreatic cancer that
> started in 2020 or later** (roughly 2,900 trials).

Every one of these settings lives in one file — [`config.py`](config.py) — so
the scope is easy to find and change.

## Project layout

```
Lanster/
├── config.py          # every setting in one place (the control panel)
├── ingest.py          # step 2: downloads trials and builds the database
│
├── helpers/           # small reusable building blocks (one job each)
│   ├── api_client.py  #   fetch trials from ClinicalTrials.gov
│   └── database.py    #   create / open / query the SQLite file
│
├── agent/             # the Q&A agent (router, SQL path, retrieval, synthesis)
├── eval/              # the evaluation harness (labeled set, runner, report)
│
├── data/
│   ├── raw/           # untouched JSON from the API (git-ignored, rebuildable)
│   └── trials.db      # SQLite database (git-ignored, rebuildable)
│
├── requirements.txt   # Python packages
├── .env.example       # template for your LLM API key
└── README.md
```

The `helpers/`, `agent/` and `eval/` folders are set up now so the shape of the
project is clear. Their files get written in the steps that follow — `ingest.py`
and the helpers come next, in step 2.

## Setup

1. Install Python 3.11 or newer.
2. Install the packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Later, when we add an LLM: copy `.env.example` to `.env` and add your key.
   (Not needed yet — ClinicalTrials.gov requires no key.)

## How to run

_Coming in the next steps._ The plan:

- `python ingest.py` — download the data and build `data/trials.db`
- agent and evaluation commands to follow

## How I used AI

_Filled in honestly as the project grows._ So far: the project is being built
step by step with Claude Code, and I review and explain each step before moving
to the next, so I can extend the system myself.
