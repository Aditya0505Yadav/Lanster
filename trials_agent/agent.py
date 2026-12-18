"""
The agent loop (the orchestration).

We describe two tools to Claude and run a loop: send the question, let Claude
decide whether to call a tool, run the tool it picked, send the result back,
and repeat until Claude stops calling tools. That final message is the answer,
and we run the citation check on it.

- More than one LLM call: any question that uses a tool is at least two calls
  (decide, then synthesize).
- The model may call a tool again (e.g. widen a filter if nothing matched),
  and may call both tools in one turn.
- Out-of-scope and ambiguous questions are answered with NO tool call, so the
  agent reports its limits honestly.

The notebook keeps `client` as a global; here `ask` takes a `client` argument
so it can be unit-tested with a stub. If none is given it makes a real one.
"""
import json
import os
from datetime import date
from pathlib import Path

from .tools import run_structured, run_exploratory, STATUSES
from .validate import validate

MODEL = "claude-sonnet-5-5"      # cheap, capable; ~$2 / $10 per MTok

TOOLS = [
    {
        "name": "query_trials",
        "description": "Count or list trials by exact filters. Use for 'how many...', 'which...', 'list...', 'who sponsors...' questions. Combine all filters the question needs in ONE call.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cancer_type": {"type": "string", "enum": ["breast", "pancreatic"]},
                "phase": {"type": "string", "enum": ["PHASE2", "PHASE3"]},
                "status": {"type": "string", "enum": sorted(STATUSES)},
                "keyword": {"type": "string", "description": "One word or phrase that must appear in the trial's title, summary or conditions, e.g. 'olaparib' or 'triple negative'."},
                "sponsor": {"type": "string", "description": "Part of the lead sponsor's name, e.g. 'AstraZeneca'."},
                "started_from": {"type": "string", "description": "Start date on or after, YYYY-MM-DD (compared by month)."},
                "started_to": {"type": "string", "description": "Start date on or before, YYYY-MM-DD (compared by month)."},
            },
            "required": ["cancer_type"],
        },
    },
    {
        "name": "search_trials",
        "description": "Find the trials most relevant to some keywords and read their summaries. Use for open questions about approaches or the landscape. It returns a sample, so never use it to count.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cancer_type": {"type": "string", "enum": ["breast", "pancreatic"]},
                "keywords": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["cancer_type", "keywords"],
        },
    },
]

AGENT_SYSTEM = f"""You are a clinical-trials assistant. Our database has ONLY interventional
Phase 2 and Phase 3 trials for breast and pancreatic cancer, started 2020 or later.
Today is {date.today()}.

- Counting / filtering question -> call query_trials.
- Open question about approaches / the landscape -> call search_trials.
- Any other cancer or topic -> do NOT call a tool; say we only cover breast and pancreatic trials.
- Ambiguous question -> ask one short clarifying question instead of calling a tool.
- If no trials match, say so. Never drop a filter the user asked for just to get results.

Start your final reply with exactly one of these tags:
[ANSWERED] you answered from the trials
[NO_MATCHES] the question is in scope but no trials match
[OUT_OF_SCOPE] this database cannot answer the question
[CLARIFY] you are asking the user a clarifying question

Final answer: use ONLY the trials the tools returned, use the exact count a tool gives,
cite trials by NCT id like (NCT05546411), and be concise.
If the user asks which trials and the tool returned all of them, cite every one."""


def _load_env():
    """So `ask()` works from a .env file, the same way the notebook and the eval do.
    Only used when no key is already in the environment."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    env = Path(__file__).resolve().parent.parent / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line.startswith("ANTHROPIC_API_KEY=") and not line.startswith("#"):
                os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")


def run_tool(name, args):
    """Run the tool Claude picked. A rejected call goes back to Claude as an error."""
    try:
        if name == "query_trials":
            rows = run_structured(args)
            return {"count": len(rows), "trials": rows[:20]}
        if name == "search_trials":
            return {"trials": run_exploratory(args)}
        return {"error": "unknown tool"}
    except ValueError as e:
        return {"error": str(e)}


def ask(question, client=None, model=MODEL, max_steps=4, trace=None):
    """Answer one question. Pass trace=[] to record which tools were called."""
    if client is None:
        _load_env()
        from anthropic import Anthropic
        client = Anthropic()

    messages = [{"role": "user", "content": question}]
    retrieved = []                                   # every trial any tool returned

    for _ in range(max_steps):
        reply = client.messages.create(
            model=model, max_tokens=4096,
            system=AGENT_SYSTEM, tools=TOOLS, messages=messages,
        )
        if trace is not None:
            trace.append({"usage": [reply.usage.input_tokens, reply.usage.output_tokens]})

        if reply.stop_reason != "tool_use":          # Claude is done -> final answer
            answer = "".join(b.text for b in reply.content if b.type == "text")
            return validate(answer, retrieved)

        # Claude asked for one or more tools: run them and send the results back.
        messages.append({"role": "assistant", "content": reply.content})
        results = []
        for block in reply.content:
            if block.type == "tool_use":
                out = run_tool(block.name, block.input)
                if trace is not None:
                    trace.append({"tool": block.name, "input": block.input, "output": out})
                retrieved += out.get("trials", [])
                results.append({"type": "tool_result",
                                "tool_use_id": block.id,
                                "content": json.dumps(out)})
        messages.append({"role": "user", "content": results})

    return "Stopped after several steps without a final answer."
