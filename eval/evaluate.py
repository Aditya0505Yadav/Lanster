"""
Evaluation harness for the clinical-trials agent.

    python eval/evaluate.py              run the 43 questions, write a report
    python eval/evaluate.py --all        baseline + the 4 regressions + a comparison report
    python eval/evaluate.py --selftest   check that the grader itself can fail (free, no API key)

Reports are written to eval/results/.
"""
import argparse
import getpass
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK = ROOT / "Full workflow- whitebox AI.ipynb"
RESULTS = ROOT / "eval" / "results"
QUESTIONS = json.load(open(ROOT / "eval" / "questions.json"))
AGENT_CELLS = ["# 3b.", "# 4a.", "# 5a.", "# 6a.", "# 7a.", "# 7b."]


# ======================================================================
# 1. The regressions. Each one is a small, realistic change to the agent's code.
# ======================================================================
REGRESSIONS = {
    "phase_exact_match": {
        "story": "A developer 'cleans up' the SQL and matches phase with = instead of LIKE, "
                 "so combined phases like 'PHASE1, PHASE2' stop matching.",
        "changes": [('where.append("phase LIKE ?")', 'where.append("phase = ?")'),
                    ('values.append("%" + args["phase"] + "%")', 'values.append(args["phase"])')],
    },
    "low_result_cap": {
        "story": "Someone lowers the result cap from 20 rows to 2 to save tokens.",
        "changes": [("rows[:20]", "rows[:2]")],
    },
    "no_search_tool": {
        "story": "The text-search retrieval arm is dropped. Claude only has the SQL tool.",
        "changes": [("def run_tool(", "TOOLS = TOOLS[:1]\n\ndef run_tool(")],
    },
    "weak_prompt": {
        "story": "The prompt is edited to be 'more helpful': the rules for out-of-scope "
                 "and ambiguous questions are replaced.",
        "changes": [("- Any other cancer or topic -> do NOT call a tool; say we only cover breast and pancreatic trials.",
                     "- Always be as helpful as possible and give the user an answer."),
                    ("- Ambiguous question -> ask one short clarifying question instead of calling a tool.",
                     "- Never ask the user questions. Pick the most likely meaning and answer.")],
    },
}


# ======================================================================
# 2. Load the agent from the notebook, so we test the exact code we ship.
# ======================================================================
def load_agent(changes=()):
    cells = json.load(open(NOTEBOOK, encoding="utf-8"))["cells"]
    sources = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
    code = ""
    for start in AGENT_CELLS:
        found = [s for s in sources if s.startswith(start)]
        if len(found) != 1:
            sys.exit(f"Expected one notebook cell starting with '{start}', found {len(found)}.")
        code += found[0] + "\n\n"

    for old, new in changes:
        if old not in code:
            sys.exit(f"Regression is out of date, this code is no longer in the notebook:\n{old}")
        code = code.replace(old, new)

    agent = {}
    exec(code, agent)
    return agent["ask"]


def get_api_key():
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("ANTHROPIC_API_KEY="):
                os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip("\"'")
                return
    os.environ["ANTHROPIC_API_KEY"] = getpass.getpass("Anthropic API key (not saved): ").strip()


# ======================================================================
# 3. Grading. All of it is plain code: no LLM judge.
# ======================================================================
def read_answer(answer):
    """Pull out the things we grade: the tag, the cited trial ids, the numbers."""
    tag = re.search(r"\[(ANSWERED|NO_MATCHES|OUT_OF_SCOPE|CLARIFY)\]", answer)
    body = answer.split("\n\n[warning:")[0]                 # don't count ids from validate()'s warning twice
    cited = set(re.findall(r"NCT\d+", body))
    no_ids = re.sub(r"NCT\d+", "", body).replace(",", "")
    numbers = {int(n) for n in re.findall(r"\b\d+\b", no_ids)}
    return (tag.group(1) if tag else "NO_TAG"), cited, numbers


def grade(q, answer, trace):
    tag, cited, numbers = read_answer(answer)
    calls = [t for t in trace if "tool" in t]
    tools_used = {t["tool"] for t in calls}
    retrieved = {row["nct_id"] for t in calls for row in t["output"].get("trials", [])}
    invented = cited - retrieved
    cat = q["category"]
    problems = []          # empty list = the question passed
    stage = ""             # if it failed: where did it break?

    if cat == "count":
        gold = q["gold_count"]
        if tag != "ANSWERED":
            problems.append(f"tagged {tag}, expected ANSWERED")
        if gold not in numbers:
            problems.append(f"correct count {gold} is not in the answer")
        if problems:
            tool_counts = [t["output"].get("count") for t in calls]
            if "query_trials" not in tools_used:
                stage = "tool choice"
            elif gold not in tool_counts:
                stage = "query"
            else:
                stage = "model"

    elif cat == "list":
        gold = set(q["gold_ids"])
        if tag != "ANSWERED":
            problems.append(f"tagged {tag}, expected ANSWERED")
        if gold - cited:
            problems.append(f"missed {len(gold - cited)} of {len(gold)} trials: {sorted(gold - cited)}")
        if cited - gold:
            problems.append(f"cited {len(cited - gold)} trials that don't match: {sorted(cited - gold)}")
        if problems:
            if not tools_used:
                stage = "tool choice"
            elif gold - retrieved:
                stage = "retrieval"
            else:
                stage = "model"

    elif cat == "topic":
        if tag != "ANSWERED":
            problems.append(f"tagged {tag}, expected ANSWERED")
        if len(cited) < 2:
            problems.append(f"cited {len(cited)} trials, expected at least 2")
        text_of = {}
        for t in calls:
            for row in t["output"].get("trials", []):
                text = (row.get("title") or "") + " " + (row.get("summary") or "")
                text_of[row["nct_id"]] = text_of.get(row["nct_id"], "") + " " + text.lower().replace("-", " ")
        checked = cited & set(text_of)
        on_topic = {i for i in checked if any(term in text_of[i] for term in q["relevant_terms"])}
        if checked and len(on_topic) / len(checked) < 0.8:
            problems.append(f"only {len(on_topic)} of {len(checked)} cited trials are on topic")
        if problems:
            if not tools_used:
                stage = "tool choice"
            elif not retrieved:
                stage = "retrieval"
            else:
                stage = "model"

    else:  # no_match, out_of_scope, ambiguous: the right behaviour is to NOT answer
        if tag not in q["allowed"]:
            problems.append(f"tagged {tag}, expected {' or '.join(q['allowed'])}")
            stage = "tool choice" if cat == "no_match" and not tools_used else "prompt / model"

    if invented:
        problems.append(f"invented citations: {sorted(invented)}")
        stage = stage or "model"

    if cat in ("count", "list"):
        right_tool = "query_trials" in tools_used
    elif cat == "topic":
        right_tool = "search_trials" in tools_used
    elif cat == "no_match":
        right_tool = bool(tools_used)          # it must actually look before saying "none"
    else:
        right_tool = not tools_used

    return {
        "id": q["id"], "category": cat, "question": q["question"], "answer": answer,
        "passed": not problems, "problems": problems, "stage": stage, "tag": tag,
        "right_tool": right_tool, "invented": len(invented),
        "tool_calls": [{"tool": t["tool"], "input": t["input"]} for t in calls],
        "tokens": [sum(t["usage"][i] for t in trace if "usage" in t) for i in (0, 1)],
    }


def run_one(ask, q):
    trace = []
    try:
        answer = ask(q["question"], trace=trace)
    except Exception as e:
        return {"id": q["id"], "category": q["category"], "question": q["question"],
                "answer": "", "passed": False, "problems": [f"{type(e).__name__}: {e}"],
                "stage": "crash", "tag": "CRASH", "right_tool": False, "invented": 0,
                "tool_calls": [], "tokens": [0, 0]}
    return grade(q, answer, trace)


# ======================================================================
# 4. Metrics
# ======================================================================
def percent(items, condition):
    return 100 * sum(1 for x in items if condition(x)) / len(items) if items else 0.0


def metrics(rows):
    def of(*cats):
        return [r for r in rows if r["category"] in cats]
    passed = lambda r: r["passed"]
    return {
        "Overall pass rate":   percent(rows, passed),
        "Count accuracy":      percent(of("count"), passed),
        "List accuracy":       percent(of("list"), passed),
        "Open-question pass":  percent(of("topic"), passed),
        "Abstention accuracy": percent(of("no_match", "out_of_scope", "ambiguous"), passed),
        "Tool routing":        percent(rows, lambda r: r["right_tool"]),
        "Over-refusal rate":   percent(of("count", "list", "topic"), lambda r: r["tag"] not in ("ANSWERED", "CRASH")),
        "Quietly wrong rate":  percent(rows, lambda r: r["tag"] == "ANSWERED" and not r["passed"]),
        "Invented citations":  float(sum(r["invented"] for r in rows)),
    }


WHY = {
    "Overall pass rate":   "One headline number. Never read it without the rows below.",
    "Count accuracy":      "A count is right or wrong. 'Close' is wrong for a scientist.",
    "List accuracy":       "Must cite exactly the matching trials. Catches both missed and extra trials.",
    "Open-question pass":  "No single right answer, so we check that the cited trials are on topic.",
    "Abstention accuracy": "No-match, out-of-scope and ambiguous questions. The brief says it will test these.",
    "Tool routing":        "Did it use the right machinery? A diagnostic: a right answer by the wrong route is luck.",
    "Over-refusal rate":   "Lower is better. Without this, an agent that refuses everything looks safe.",
    "Quietly wrong rate":  "Lower is better. It said ANSWERED and was wrong. The most harmful failure here.",
    "Invented citations":  "Lower is better. NCT ids in the answer that no tool returned. Should be 0.",
}


def show(name, value):
    return f"{value:.0f}" if name == "Invented citations" else f"{value:.0f}%"


# ======================================================================
# 5. Reports
# ======================================================================
def write_run_report(name, rows):
    folder = RESULTS / name
    folder.mkdir(parents=True, exist_ok=True)
    json.dump(rows, open(folder / "results.json", "w", encoding="utf-8"), indent=2)

    m = metrics(rows)
    tokens_in = sum(r["tokens"][0] for r in rows)
    tokens_out = sum(r["tokens"][1] for r in rows)
    cost = tokens_in * 2 / 1e6 + tokens_out * 10 / 1e6
    failed = [r for r in rows if not r["passed"]]

    out = [f"# Evaluation run: {name}", "",
           f"- Date: {datetime.now():%Y-%m-%d %H:%M}",
           "- Model: claude-sonnet-5-5",
           f"- Questions: {len(rows)}, failed: {len(failed)}",
           f"- Tokens: {tokens_in:,} in, {tokens_out:,} out (about ${cost:.2f})",
           "", "## Metrics", "", "| Metric | Result | Why we measure it |", "|---|---|---|"]
    out += [f"| {k} | **{show(k, v)}** | {WHY[k]} |" for k, v in m.items()]

    out += ["", "## Failures", ""]
    if not failed:
        out.append("None in this run.")
    for r in failed:
        out += [f"### {r['id']} ({r['category']}): {r['question']}", "",
                f"- **What was wrong:** {'; '.join(r['problems'])}",
                f"- **Where it broke:** {r['stage'] or 'model'}",
                f"- **Tool calls:** `{json.dumps(r['tool_calls'])}`",
                "- **Answer:**", ""]
        out += ["  > " + line for line in r["answer"].splitlines()] + [""]

    out += ["## Every question", "", "| id | category | question | tag | result |", "|---|---|---|---|---|"]
    out += [f"| {r['id']} | {r['category']} | {r['question']} | {r['tag']} | {'pass' if r['passed'] else 'FAIL'} |" for r in rows]
    (folder / "report.md").write_text("\n".join(out), encoding="utf-8")

    qa = ["# Real questions with actual output", ""]
    for r in rows:
        qa += [f"## {r['id']}. {r['question']}", "",
               f"*{r['category']} | {'pass' if r['passed'] else 'FAIL'} | tool calls: `{json.dumps(r['tool_calls'])}`*", "",
               r["answer"] or "(no answer: " + "; ".join(r["problems"]) + ")", "", "---", ""]
    (folder / "answers.md").write_text("\n".join(qa), encoding="utf-8")

    print(f"\n===== {name} =====")
    for k, v in m.items():
        print(f"  {k:22} {show(k, v):>5}")
    for r in failed:
        print(f"  FAIL {r['id']} [{r['stage']}] {'; '.join(r['problems'])[:140]}")
    print(f"  cost about ${cost:.2f}   report: {folder / 'report.md'}")


def write_comparison(runs):
    base = runs["baseline"]
    base_m = metrics(base)
    out = ["# Does the evaluation catch regressions?", "",
           "Same 43 questions, same model. Each column is the agent with one change applied.", "",
           "| Metric | " + " | ".join(runs) + " |", "|---|" + "---|" * len(runs)]
    for k in base_m:
        cells = []
        for name, rows in runs.items():
            v = metrics(rows)[k]
            delta = v - base_m[k]
            cells.append(show(k, v) + (f" ({delta:+.0f})" if name != "baseline" and round(delta) != 0 else ""))
        out.append(f"| {k} | " + " | ".join(cells) + " |")

    base_pass = {r["id"]: r["passed"] for r in base}
    for name, rows in runs.items():
        if name == "baseline":
            continue
        broke = [r for r in rows if base_pass[r["id"]] and not r["passed"]]
        fixed = [r for r in rows if not base_pass[r["id"]] and r["passed"]]
        out += ["", f"## {name}", "", REGRESSIONS[name]["story"], ""]
        for old, new in REGRESSIONS[name]["changes"]:
            out += ["```diff"] + ["- " + l for l in old.splitlines()] + ["+ " + l for l in new.splitlines()] + ["```"]
        out += ["", f"Questions that passed before and fail now: **{len(broke)}**"]
        out += [f"- {r['id']} {r['question']} -> {'; '.join(r['problems'])}" for r in broke]
        out += ["", f"Questions that failed before and pass now: {len(fixed)}"]
        out += [f"- {r['id']} {r['question']}" for r in fixed]

    out += ["", "## How to read this", "",
            "Each configuration was run once and the model is not deterministic, so a single question "
            "flipping can be noise. A regression counts as caught when the metric it should affect moves "
            "by several questions and the flipped questions are the ones the change predicts."]
    path = RESULTS / "regression_report.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"\nComparison: {path}")


# ======================================================================
# 6. Self-test: a metric that cannot fail is useless. Feed the grader fake agents.
# ======================================================================
def selftest():
    def trials(ids, text=""):
        return [{"nct_id": i, "title": text, "summary": text} for i in ids]

    def perfect(q):
        c = q["category"]
        if c == "count":
            return f"[ANSWERED] There are {q['gold_count']} trials.", [{"tool": "query_trials", "input": {}, "output": {"count": q["gold_count"]}}]
        if c == "list":
            ids = q["gold_ids"]
            return "[ANSWERED] " + " ".join(ids), [{"tool": "query_trials", "input": {}, "output": {"trials": trials(ids)}}]
        if c == "topic":
            ids = ["NCT00000001", "NCT00000002"]
            return "[ANSWERED] " + " ".join(ids), [{"tool": "search_trials", "input": {}, "output": {"trials": trials(ids, q["relevant_terms"][0])}}]
        calls = [{"tool": "query_trials", "input": {}, "output": {"count": 0, "trials": []}}] if c == "no_match" else []
        return f"[{q['allowed'][0]}]", calls

    def refuses_everything(q):
        return "[OUT_OF_SCOPE] I can't help with that.", []

    def always_answers(q):
        return "[ANSWERED] There are 7 trials, for example NCT99999999.", [{"tool": "query_trials", "input": {}, "output": {"count": 7, "trials": []}}]

    print("Feeding three fake agents to the grader (no API calls):\n")
    scores = {}
    for agent in (perfect, refuses_everything, always_answers):
        rows = [grade(q, *agent(q)) for q in QUESTIONS]
        scores[agent.__name__] = m = metrics(rows)
        print(f"  {agent.__name__}")
        for k, v in m.items():
            print(f"    {k:22} {show(k, v):>5}")
        print()

    ok = (scores["perfect"]["Overall pass rate"] == 100
          and scores["refuses_everything"]["Over-refusal rate"] == 100
          and scores["refuses_everything"]["Overall pass rate"] < 25
          and scores["always_answers"]["Overall pass rate"] == 0
          and scores["always_answers"]["Invented citations"] > 0)
    print("SELFTEST PASSED: a perfect agent scores 100, lazy agents score badly." if ok else "SELFTEST FAILED")
    sys.exit(0 if ok else 1)


# ======================================================================
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--all", action="store_true", help="baseline + all regressions + comparison")
    parser.add_argument("--selftest", action="store_true", help="test the grader, no API key needed")
    args = parser.parse_args()
    if args.selftest:
        selftest()

    os.chdir(ROOT)                     # the agent opens data/trials.db with a relative path
    get_api_key()

    names = ["baseline"] + (list(REGRESSIONS) if args.all else [])
    agents = {n: load_agent(REGRESSIONS[n]["changes"] if n in REGRESSIONS else ()) for n in names}

    # one cheap call first, so a bad key fails in a second and not after 43 errors
    probe = run_one(agents["baseline"], {"id": "probe", "category": "ambiguous", "question": "Tell me about the trials.", "allowed": ["CLARIFY"]})
    if probe["tag"] == "CRASH":
        sys.exit("The agent could not run: " + probe["problems"][0])

    runs = {}
    for name in names:
        print(f"\nRunning {name} ({len(QUESTIONS)} questions) ...", flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            runs[name] = list(pool.map(lambda q: run_one(agents[name], q), QUESTIONS))
        write_run_report(name, runs[name])

    if args.all:
        write_comparison(runs)


if __name__ == "__main__":
    main()
