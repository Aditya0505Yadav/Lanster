# Agent / AI Engineer: Take-Home Challenge

**Time estimate:** 8–12 hours · **Window:** 7 days from receipt

This exercise evaluates how you build and measure an LLM system that has to give
grounded answers over messy real-world data. The evaluation work matters as much to
us as the agent itself.

The brief is deliberately underspecified. Decide what matters, build that, and
document the calls you made.

---

## Scenario

Lantern's research scientists need to ask plain-language questions about the oncology
clinical trial landscape: what is being tested, in whom, by whom, at what phase, and
what changed recently. Today they browse registries by hand, which does not support
questions like *"which Phase 3 trials for triple-negative breast cancer started
enrolling in the last year, and who is sponsoring them?"*

Build a small agent system that answers questions like these, and build the
evaluation that measures how often it is right.

Your grounding corpus is the **ClinicalTrials.gov API v2** (public, no key). Ingest a
few hundred to a few thousand trials. Ingestion is not what we are assessing, so keep
it simple. How far you narrow the domain is your call; document it.

---

## Part 1: The agent

Take a natural-language question and return a grounded, cited answer.

It must involve more than one LLM call. We want to see orchestration: a decision
about how to answer, retrieval or query execution, and synthesis, with the model able
to take more than one step when the question needs it. A tool loop, a small graph or
an explicit planner are all acceptable designs, and we will ask why you chose yours.

Handle at least two genuinely different question shapes. "How many Phase 2 pancreatic
cancer trials are recruiting?" and "what is the general approach to treating DIPG in
trials right now?" require different machinery.

We will test it with questions your corpus cannot answer, questions with no matches,
and questions with more than one reasonable reading. A system that handles fewer
question types and reports its limits accurately scores better than one that answers
everything and is sometimes quietly wrong.

Text-to-SQL is a reasonable approach and we are not asking you to avoid it. If you
use it, show us how you constrain what reaches the database when the model emits
something you did not anticipate.

Use any model provider you like. Free tiers and local models via Ollama are fine.

## Part 2: The evaluation

Build an evaluation harness that measures whether your system is right, and make the
case that your metrics capture what matters rather than what is easy to count. We
want one command to run it, a readable report, and the results of the run you
actually did, including failures.

Then introduce a realistic regression and show the evaluation catching it. Drop a
retrieval arm, loosen a threshold, lower a result cap, or degrade a prompt, and show
which metric moves. If a change that plausible moves nothing, that is a finding about
your evaluation, and reporting it scores better than omitting it.

## Part 3: The write-up

A short document, not a deck.

We read most closely for what your system gets wrong, and whether you can distinguish
a retrieval problem from a prompt problem from a data problem from a model problem.

Beyond that, tell us what you would want to know if you were inheriting this system,
and be direct about what you did not build and what you did not verify. Include a
brief friction log covering where the tools, frameworks or model gave you trouble.

---

## Scope and time

Both parts should be present, but you do not need to split your time evenly. Weight
it toward your strengths and state in your README where you invested and what you
traded away. That choice is part of what we are reading.

## How we evaluate

Evaluation rigor, weighted heaviest. System design. Accuracy about what the system
does. How much of the work you drove yourself. Whether we can follow your reasoning.

Submissions that score poorly: a single prompt with a long instruction block
presented as an agent; a framework demo where the framework made the design
decisions; evaluation added as an afterthought, or metrics that cannot fail; polished
prose over a shallow implementation; a prototype described as production-ready.

## Submitting

A repository, as a GitHub link or archive, with a README covering how to run both the
agent and the evaluation. Include your labeled set and harness, your evaluation
results, the write-up, and a set of real questions with actual output, including the
difficult ones.

No video, no slide deck.

## Using AI

Use whatever you like: Claude Code, Copilot, Cursor, ChatGPT. We use these daily.

We do expect your architecture, prompts, guardrails and evaluation design to reflect
your own understanding. In the follow-up we will ask you to walk through specific
decisions and to extend the system live without AI assistance.

Include a short "How I used AI" section in your README. Honesty is the only
requirement. "The model wrote most of the ingestion, I designed the evaluation and
the retrieval" is a fine answer.

## Practical notes

- **Keys:** ClinicalTrials.gov needs none. Document where any model API key goes and
  do not commit it.
- **Cost:** keep it under about $5. A cheap model for the loop is fine; tell us if
  you used one.
- **Time:** past roughly 12 hours you are over-building. We would rather see a
  smaller system with a real evaluation than a large one without. Submit what you
  have with notes on what comes next.

## After you submit

A 60-minute conversation where we read your code together, so have it open and
runnable. We will ask you to extend it live and discuss your evaluation design.

Thank you for the time this takes.
