"""
Unit tests for the orchestration loop, using a stub Claude client so no API key
is needed. These prove the loop does what the design claims: run two tools in one
turn, run tools across turns, and recover from a rejected tool call.
"""
from trials_agent.agent import ask


# --- a tiny stub that plays back a scripted list of Claude replies ------------
class Block:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Usage:
    input_tokens = 10
    output_tokens = 5


class Reply:
    def __init__(self, blocks, stop):
        self.content = blocks
        self.stop_reason = stop
        self.usage = Usage()


class StubClient:
    def __init__(self, replies):
        self._replies = list(replies)
        self.messages = self

    def create(self, **kwargs):
        return self._replies.pop(0)


def tool_use(name, inp, i):
    return Block(type="tool_use", name=name, input=inp, id=i)


def text(t):
    return Block(type="text", text=t)


def test_two_tools_in_one_turn():
    client = StubClient([
        Reply([tool_use("query_trials", {"cancer_type": "pancreatic", "phase": "PHASE2", "status": "RECRUITING"}, "t1"),
               tool_use("search_trials", {"cancer_type": "breast", "keywords": ["immunotherapy"]}, "t2")], "tool_use"),
        Reply([text("[ANSWERED] done.")], "end_turn"),
    ])
    trace = []
    ask("multi-tool question", client=client, trace=trace)
    tools = [t["tool"] for t in trace if "tool" in t]
    assert set(tools) == {"query_trials", "search_trials"}


def test_two_tools_across_turns():
    client = StubClient([
        Reply([tool_use("query_trials", {"cancer_type": "pancreatic", "keyword": "zzznomatch"}, "s1")], "tool_use"),
        Reply([tool_use("search_trials", {"cancer_type": "pancreatic", "keywords": ["kras"]}, "s2")], "tool_use"),
        Reply([text("[ANSWERED] after a second tool call.")], "end_turn"),
    ])
    trace = []
    ask("needs two steps", client=client, trace=trace)
    tools = [t["tool"] for t in trace if "tool" in t]
    assert tools == ["query_trials", "search_trials"]


def test_rejected_filter_comes_back_as_error_and_loop_recovers():
    client = StubClient([
        Reply([tool_use("query_trials", {"cancer_type": "pancreatic", "status": "Recruiting"}, "e1")], "tool_use"),  # bad case
        Reply([text("[ANSWERED] recovered after the error.")], "end_turn"),
    ])
    trace = []
    answer = ask("bad filter", client=client, trace=trace)
    tool_out = [t["output"] for t in trace if "tool" in t][0]
    assert "error" in tool_out                       # the guardrail's message went back to the model
    assert "recovered" in answer                     # and the loop kept going


def test_thinking_block_before_text_is_handled():
    # Sonnet 5.5 can put a thinking block first; we must read text blocks only.
    client = StubClient([
        Reply([Block(type="thinking", thinking="...reasoning..."),
               text("[OUT_OF_SCOPE] we only cover breast and pancreatic.")], "end_turn"),
    ])
    answer = ask("what about lung cancer?", client=client)
    assert answer.startswith("[OUT_OF_SCOPE]")
