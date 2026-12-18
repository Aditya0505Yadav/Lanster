# Write-up

This is a small agent that answers questions about breast and pancreatic cancer
trials, plus an evaluation that measures how often it is right. On the 43-question
test set it scores **98%**. Below: how it works, the one thing it gets wrong, how the
evaluation tells different kinds of failure apart, and what I'd fix next.

## How the agent answers a question

One model, two tools, and a short loop I wrote by hand — not a framework, and not one
big prompt pretending to be an agent. Every question goes through three steps:

1. **Decide.** Claude reads the question and either picks a tool or answers with no
   tool at all. Out-of-scope and vague questions never touch the database.
2. **Look it up.** My code runs the tool Claude chose:
   - `query_trials` — counts and filters (how many, which, who sponsors).
   - `search_trials` — finds relevant trials and their summaries, for open questions.
   Claude sends simple fields like `cancer_type=breast`; it never writes SQL. My code
   checks those fields against an allow-list and builds the query safely.
3. **Write the answer.** The result goes back to Claude, which writes the reply and
   cites trials by ID. A last check confirms every ID it used was really returned.

So every real answer takes at least two model calls — decide, then write. That is the
whole reason for a loop instead of a single prompt.

**If a question needs both tools** — for example *"how many breast cancer trials use
immunotherapy, and what's the general approach?"* needs a count *and* a summary — the
loop handles it two ways, and Claude picks:

- **In one turn:** Claude asks for both tools at once; my code runs both and sends the
  results back together.
- **Across turns:** Claude calls one tool, reads the result, then calls the other.

Either way, the loop keeps every trial each tool returned and Claude writes the final
answer from all of it. It stops after 4 steps as a safety net. Both paths have tests.

**Why one model with tools, not a framework or a multi-agent setup:** the job here is
small — pick a tool, maybe call another, then answer. A ~40-line loop does that and I
can read every line of it. A framework would make those choices for me, which is
exactly what the brief warns against.

## How well it works

The baseline run was **98%** (42 of 43 questions), on `claude-sonnet-5-5`, about $0.49.

| Metric | Result | What it means |
|---|---|---|
| Overall pass | 98% | 42 of 43 questions correct |
| Count accuracy | 92% | 11 of 12 counting questions exact |
| List accuracy | 100% | cited exactly the right trials |
| Open-question pass | 100% | cited trials were on topic |
| Abstention accuracy | 100% | correctly declined / asked back when it should |
| Tool routing | 100% | used the right tool every time |
| Over-refusal | 0% | never refused a question it could answer |
| Quietly wrong | 2% | answered and was wrong on 1 question |
| Invented citations | 0 | never made up a trial ID |

A score this high is the kind of number you should distrust, so two things back it up:

- **The grader can fail.** Before any real run, it grades three fake agents: a perfect
  one, one that refuses everything, and one that answers everything with nonsense. They
  score 100 / 19 / 0. If a metric stayed at 100 no matter what, it would be useless.
- **The regressions move it.** When I break the agent on purpose (below), the scores
  drop in the places you'd expect.

## The one thing it gets wrong

> *How many Phase 3 breast cancer trials have not started recruiting yet?*
> Correct answer: **69**. The agent said **68**.

The agent chose the right tool and the right filters — the problem is a one-trial
disagreement between its SQL and the answer key. The answer key is computed separately
from the raw data (so a bug in the agent's SQL can't hide in the key too), and the two
count one trial differently, most likely a phase or wording edge case.

The grader marks this a **query** problem, not a model problem — and that's correct:
the model reported exactly the number the tool gave it. I have **not** tracked down the
exact trial; that's the first thing I'd do next. I kept the count metric strict on
purpose: "68 vs 69" is close, but to a scientist a count is either right or wrong.

## Telling the four kinds of problem apart

The brief asks whether I can tell a **retrieval** problem from a **prompt** problem from
a **data** problem from a **model** problem. The grader tags every failure with the
*stage* where it broke, and the four regressions each light up a different stage:

| What I broke | What should get worse | What actually moved | Kind of problem |
|---|---|---|---|
| Match phase with `=` instead of `LIKE` | count accuracy | Count **92 → 58** | query |
| Return only 2 trials instead of 20 | list accuracy, **not** counts | List **100 → 38**, Count stayed **92** | retrieval |
| Remove the text-search tool | tool routing + open questions | Open **100 → 50**, Tool routing **100 → 86** | tool choice / model |
| Weaken the prompt's "when to refuse" rules | abstention | Abstention **100 → 76** | prompt |

The clearest one is the result cap. Cutting it to 2 trials wrecked list accuracy (the
model could only cite 2 of the matching trials) but **count accuracy didn't move at
all**, because the count is taken before the cap. The two metrics moving independently
is the proof that they measure different things.

One honest result: weakening the prompt only dropped abstention to 76%, not lower. It
made the agent answer the 4 vague questions instead of asking for clarification, but it
still refused genuinely out-of-scope questions, because the first line of the prompt
still says the database only covers breast and pancreatic cancer. So a plausible change
moved less than I expected — worth reporting rather than hiding.

## What you'd want to know if you took this over

- **The agent trusts the tool's count completely** (by design — the model shouldn't
  re-count). So a wrong count is a SQL or data problem; look in `run_structured` and
  `make_labels.py`, not the prompt.
- **`search_trials` just ranks by keyword overlap** — nothing cleverer. It works for the
  open questions in the set but has no idea about synonyms, so it leans on the model
  picking good keywords.
- **The answer key is only as fresh as the day I pulled the data.** Trial counts change
  on ClinicalTrials.gov, so if you re-download, re-run `make_labels.py` or the key will
  drift from the data.
- **The agent passes at most 20 trials to the model.** Fine here (the list questions top
  out around 6 trials), but a "list all 242" question couldn't be fully cited — the agent
  says so instead of inventing.

## What I did not build or verify

- No memory between questions — each one stands alone. "What about Phase 3?" is treated
  as vague on purpose, and it's in the test set as such.
- Each run was done once. The model isn't deterministic, so one question flipping is
  noise; I only call a regression "caught" when several questions move the way the change
  predicts.
- I didn't track down the exact trial behind the 68-vs-69 miss (above).
- No retry or rate-limit handling beyond the 4-step cap.
- This is a prototype for one narrow corpus. It is **not** production-ready: no logging,
  no caching, no auth, and the eval only covers the question shapes I thought of.

## Friction log

- **Claude returns "thinking" blocks.** My first loop read the first block as text and
  crashed on a thinking block. Fix: only read text blocks, and pass the full reply back
  unchanged. There's a test for this now.
- **A stale notebook kernel cost me a run.** I ran the eval after editing the agent but
  before re-running its cell, so all 43 questions crashed on the old code and the score
  printed a clean, misleading 0%. I added a guard that shouts when everything crashes.
- **The subtlest bug was a silently dropped filter.** Early on, a mis-typed
  `status="Recruiting"` was dropped instead of rejected, turning "242 recruiting" into
  "679 of everything". Making the guardrail reject anything off the allow-list fixed it —
  that's why the field check raises instead of ignoring.
- **The 68-vs-69 count gap** is still open (above).
