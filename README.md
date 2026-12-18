# Clinical-trials agent

A small agent that answers plain-language questions about oncology clinical
trials, and an evaluation that measures how often it is right.

The data is the public [ClinicalTrials.gov API v2](https://clinicaltrials.gov/data-api/api).
I narrowed the corpus to **interventional Phase 2 and Phase 3 trials for breast or
pancreatic cancer, started 2020 or later** — about 2,900 trials. That scope is my
call; it keeps the domain small enough to label answers by hand.

It handles questions like:

- *How many Phase 2 pancreatic cancer trials are recruiting?* → **242**
- *Which recruiting Phase 3 breast cancer trials mention camizestrant?* → a cited list
- *What is the general approach to treating breast cancer in trials right now?* → a grounded summary
- *What is the general approach to treating DIPG?* → "out of scope, we only cover breast and pancreatic"
- *Tell me about the trials.* → a clarifying question back

## Quick start

```bash
pip install -r requirements.txt
```

Put your Anthropic API key in a file called `.env` in this folder:

```
ANTHROPIC_API_KEY=sk-ant-...
```

`.env` is git-ignored, so the key is never committed. (The notebook and the eval
both read it from there.)

**Ask the agent a question** — just pass it in quotes:

```bash
python -m trials_agent "How many Phase 3 breast cancer trials are recruiting?"
```

Try the different question shapes — each one exercises a different path:

```bash
python -m trials_agent "Which recruiting Phase 3 breast cancer trials mention olaparib?"
python -m trials_agent "What's the general approach to treating pancreatic cancer in trials right now?"
python -m trials_agent "How many lung cancer trials are there?"   # out of scope — it says so
python -m trials_agent "Tell me about the trials."                # too vague — it asks back
```

Or from Python: `from trials_agent import ask; print(ask("..."))`. Either way it
reads your key from `.env` automatically. One question costs about a cent.

**Run the evaluation (the one command the brief asks for):**

```bash
python eval/evaluate.py            # baseline: 43 labeled questions
python eval/evaluate.py --all      # baseline + 4 regressions + a comparison
python eval/evaluate.py --selftest # check the grader can fail (free, no key)
```

Reports land in `eval/results/`.

**Run the unit tests** (offline, no key, ~0.3s):

```bash
pytest
```

If you want to rebuild the database from scratch (you don't need to — `data/trials.db`
is committed): `python -m trials_agent.ingest`.

## What's in here

```
Full workflow- whitebox AI.ipynb   the notebook: builds the whole thing step by step, with notes
trials_agent/                      the same agent code as importable modules
  ingest.py                          download trials, build the SQLite db (Steps 1-2)
  tools.py                           the two tools + the guardrail (Steps 4-5)
  validate.py                        the citation check (Step 6)
  agent.py                           the tool-calling loop (Step 7)
eval/
  make_labels.py                     builds questions.json from the raw JSON
  questions.json                     43 labeled questions (the test set)
  evaluate.py                        the one-command harness (grader + regressions)
  results/                           the output of the run I actually did
tests/                             offline unit tests for the agent and the grader
WRITEUP.md                         Part 3: what it gets wrong, and what I'd want to know
data/trials.db                     the 2,900 trials (committed so it runs out of the box)
```

The notebook is where I built and explained everything. `trials_agent/` is the exact
same logic as plain modules so it can be imported and tested — the test
`tests/test_tools.py` pins the key function to the same number the notebook prints (242).

## How the agent works

It's a **tool-calling loop** I wrote by hand — no agent framework. I gave Claude two
tools and let it decide which to use:

- `query_trials` — counts and filters. Claude sends fields (`cancer_type`, `phase`,
  `status`, `keyword`, `sponsor`, date range); **it never writes SQL.**
- `search_trials` — ranks trials by keyword overlap and returns their summaries, for
  open-ended questions.

The loop sends the question, runs whatever tool Claude picks, feeds the result back,
and repeats until Claude stops calling tools. That last message is the answer. So any
real question is at least two model calls (decide, then answer), and Claude can take
more than one step when it needs to. Out-of-scope and ambiguous questions get no tool
call at all — the agent just says so.

A question that needs both tools (a count *and* a summary) works too: Claude can call
both in one turn or one after another, and the loop collects every trial before it
writes the answer. `WRITEUP.md` has the full walkthrough of the orchestration.

**The text-to-SQL guardrail.** Because the model sends fields and not SQL, I validate
every field against a fixed allow-list before anything touches the database, then build
a parameterized query. A value that isn't on the list is rejected with an error that
goes back to Claude — it is **not** silently dropped. That matters: dropping a
mis-typed `status="Recruiting"` would quietly turn "242 recruiting trials" into "679 of
everything." `tests/test_tools.py` checks the guardrail rejects bad input and that a SQL
injection in a keyword does nothing.

**The citation check.** After Claude answers, `validate()` confirms in code that every
NCT id it cited was really one the tools returned, and flags any it invented.

## The evaluation

43 questions in six shapes, each with a known-correct answer computed **independently
from the raw JSON** (`make_labels.py`), not from the agent's own SQL — so a bug in the
SQL can't hide in the answer key too.

The metrics are built so they *can* fail, and two of them pull against each other on
purpose: **over-refusal** (refusing a question it could answer) and **quietly-wrong**
(answering when it shouldn't). Before spending anything on the real run, the harness
feeds the grader three fake agents (perfect / refuses-everything / always-answers) and
checks only the perfect one scores well — a metric stuck at 100% is useless.

See `WRITEUP.md` for the results, the one real failure, and the regressions.

## Scope and tradeoffs

I spent most of the time on the evaluation, since the brief weights it heaviest, and on
making the agent's limits honest rather than widening what it can answer. Things I
deliberately left out are in `WRITEUP.md`.

- **Cost:** the full run (baseline + 4 regressions, 215 agent runs) was about **$3.25**
  on `claude-sonnet-5-5`. A single baseline is ~$0.50.
- **Model:** Claude Sonnet 5.5, chosen for cost. Any provider would work.

## How I used AI

I used Claude Code as a pair programmer. I made the design decisions — a hand-written
tool loop instead of a framework, fields-not-SQL as the guardrail, the six evaluation
categories and the two opposing metrics, and the scope of the corpus — and I built and
ran everything in the notebook myself. The model did a lot of the actual typing: the
ingestion code, turning the notebook into the `trials_agent/` package, the unit tests,
and the first drafts of this README and the write-up. Where it mattered (the guardrail,
the grader, the regressions) the logic is mine and I can walk through it.
