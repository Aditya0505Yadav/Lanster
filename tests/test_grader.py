"""
The grader must be able to FAIL - a metric stuck at 100% measures nothing.
We feed the real grader (from eval/evaluate.py) three fake agents and check
that only the perfect one scores well. This is the same idea as notebook
Step 11, as a test. Offline, no API.
"""
import evaluate                                        # eval/ is on sys.path via conftest.py

QUESTIONS = evaluate.QUESTIONS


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


def metrics_for(agent):
    rows = [evaluate.grade(q, *agent(q)) for q in QUESTIONS]
    return evaluate.metrics(rows)


def test_perfect_agent_scores_100():
    assert metrics_for(perfect)["Overall pass rate"] == 100


def test_agent_that_refuses_everything_is_caught():
    m = metrics_for(refuses_everything)
    assert m["Over-refusal rate"] == 100
    assert m["Overall pass rate"] < 25


def test_agent_that_answers_everything_wrong_is_caught():
    m = metrics_for(always_answers)
    assert m["Overall pass rate"] == 0
    assert m["Quietly wrong rate"] == 100
    assert m["Invented citations"] > 0
