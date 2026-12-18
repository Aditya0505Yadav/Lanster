# Write-up

## How it works (orchestration)

One model, two tools, a loop I wrote by hand — not a framework, and not one big
prompt pretending to be an agent. Every question runs three phases:

1. **Decide** — Claude reads the question and either picks a tool or answers with no
   tool at all (out-of-scope and ambiguous questions never touch the database).
2. **Retrieve / query** — my code runs the tool it chose: `query_trials` for counts
   and filters, `search_trials` for open questions. Claude sends fields, never SQL,
   and the guardrail validates them before anything runs.
3. **Synthesize** — the result goes back to Claude, which writes the cited answer.
   A code-based citation check then confirms every NCT id it used was really returned.

So every real answer is at least two model calls (decide, then synthesize), which is
the point of the loop over a single prompt.

**When a question needs both tools** — e.g. *"how many breast cancer trials use
immunotherapy, and what's the general approach?"* needs a count **and** a summary. The
loop handles this two ways, and the model picks:

- **Same turn (parallel):** Claude emits two tool calls at once; my code runs both and
  sends both results back together.
- **Across turns (sequential):** Claude calls one tool, reads the result, then calls
  the next — count first, then search to describe what it counted.

Either way the loop keeps every trial each tool returned in one list and synthesizes
from all of it at the end; it stops after 4 steps as a backstop. Both paths have unit
tests in `tests/test_agent.py`.

**Why one model with tools and not multiple agents:** the coordination this task needs
— choose a tool, maybe call another, then answer — is exactly what a ~40-line loop
gives me, and I can read and debug all of it. A multi-agent framework would make those
decisions for me, which is the failure mode the brief warns about.

## Results

The baseline run was **98% overall** (42 of 43 questions), on `claude-sonnet-5-5`,
about $0.49.

| Metric | Baseline |
|---|---|
| Overall pass | 98% |
| Count accuracy | 92% (11/12) |
| List accuracy | 100% |
| Open-question pass | 100% |
| Abstention accuracy | 100% |
| Tool routing | 100% |
| Over-refusal rate | 0% |
| Quietly-wrong rate | 2% |
| Invented citations | 0 |

A near-perfect score is the kind of number you should distrust, so two things back it
up. First, the grader's self-test: feeding it a perfect agent, an agent that refuses
everything, and an agent that answers everything with nonsense gives 100% / 19% / 0%,
so the metrics clearly can fail. Second, the regressions below — when I break the agent
on purpose, the scores drop in the places you'd expect.

## The one real failure (q11)

> *How many Phase 3 breast cancer trials have not started recruiting yet?*
> Gold: **69**. Agent said **68**.

The agent picked the right tool and the right filters (`breast`, `PHASE3`,
`NOT_YET_RECRUITING`), but the tool returned 68 where the independently-computed label
says 69 — a one-trial disagreement. The grader labels this a **query** failure (the
tool's own count didn't match the gold), not a model failure, which is the right call:
the model reported exactly what the tool gave it.

The gap is at the data/query boundary: the gold is computed from the raw JSON in
`make_labels.py`, and the agent's SQL counts one trial differently — most likely a
combined-phase or conditions-string edge case where the two definitions of "a Phase 3
breast trial" diverge by one record. I have **not** pinned the exact trial; that's the
first thing I'd chase next. It's a good example of why the count metric is strict:
"68 vs 69" is a small miss, but to a scientist a count is either right or wrong.

## Telling the four failure types apart

The brief asks whether I can separate a retrieval problem from a prompt problem from a
data problem from a model problem. The grader tags every failure with a **stage**, and
the four regressions show each stage lighting up on its own:

| I broke... | What should move | What moved | Stage the grader assigned |
|---|---|---|---|
| `phase_exact_match` (SQL `=` instead of `LIKE`) | count accuracy | Count **92 → 58** | `query` (tool returned the wrong number) |
| `low_result_cap` (return 2 rows, not 20) | list accuracy, **not** counts | List **100 → 38**, Count stayed **92** | `retrieval` (right trials never reached the model) |
| `no_search_tool` (drop the text tool) | tool routing | Open-question **100 → 50**, Tool routing **100 → 86** | `tool choice` / `model` |
| `weak_prompt` ("always answer, never ask") | abstention | Abstention **100 → 76** | `prompt / model` |

The `low_result_cap` case is the one I'm happiest with: capping results gutted list
accuracy (the model could only cite 2 of the matching trials) while **count accuracy
didn't move at all**, because the count is `len(rows)` computed before the cap. That the
two metrics moved independently is the evidence that they measure different things.

One honest result: `weak_prompt` only dropped abstention to 76%, not lower. Rewriting
the out-of-scope and ambiguous rules made the agent answer the 4 ambiguous questions
instead of asking for clarification (q39–q42), but it still refused genuinely
out-of-scope questions, because the first line of the system prompt still states the
corpus is breast and pancreatic only. So a "plausible" prompt change moved less than I
expected — and per the brief, that's worth reporting rather than hiding.

## If you were inheriting this

- **The agent trusts the tool's count completely.** That's by design (the model should
  not re-count), but it means q11-style failures are query/data bugs, and the place to
  look is `run_structured` and `make_labels.py`, not the prompt.
- **`search_trials` ranks by raw keyword overlap**, nothing fancier. It's enough for the
  open questions in the set, but it has no notion of synonyms, so it depends on the model
  choosing good keywords.
- **The gold labels are only as current as the day I pulled the data.** Trial counts and
  statuses change on ClinicalTrials.gov, so if you re-ingest, re-run `make_labels.py` or
  the counts will drift from the labels.
- **The result cap is 20 rows** passed to the model. List questions in the set top out
  around 6 trials, so this is fine here, but a "list all 242" question could not be fully
  cited — the agent says so rather than inventing.

## What I did not build or verify

- No conversational memory — each question is independent. "What about Phase 3?" is
  treated as ambiguous, which is why it's in the test set.
- Each configuration was run once. The model isn't deterministic, so a single question
  flipping between runs is noise; I treat a regression as "caught" only when several
  questions move in the direction the change predicts.
- I didn't pin the exact trial behind the q11 off-by-one (above).
- No retry/backoff or rate-limit handling in the loop beyond the `max_steps` cap.
- This is a prototype for one narrow corpus. It is not production-ready: no logging,
  no caching, no auth, and the eval covers only the question shapes I thought of.

## Friction log

- **Sonnet 5.5 returns thinking blocks.** My first loop read `reply.content[0].text` and
  crashed on a thinking block. Fix: take text only from text blocks, and pass the whole
  `content` back unchanged. There's a unit test for this now.
- **A stale notebook kernel cost me a run.** I ran the eval after editing `ask()` but
  before re-running its cell, so all 43 questions crashed on an old function signature
  and the metrics printed a clean, misleading 0%. I added a guard that shouts when
  everything crashes instead of reporting 0%.
- **Silent filter-dropping was the subtlest bug.** Early on, a mis-cased
  `status="Recruiting"` was dropped instead of rejected, turning 242 into 679. Making the
  guardrail raise on any unknown value fixed it, and it's the main reason the "text-to-SQL"
  layer rejects rather than ignores.
- **The API count and my label disagree by one on q11** — still open, noted above.
