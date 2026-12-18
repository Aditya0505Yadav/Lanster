"""
Ask the agent a question from the command line:

    python -m trials_agent "How many Phase 3 breast cancer trials are recruiting?"

Needs your Anthropic key (in a .env file in the repo root, or the
ANTHROPIC_API_KEY environment variable). One question costs about a cent.
"""
import sys

from .agent import ask

EXAMPLE = "How many Phase 2 pancreatic cancer trials are recruiting?"

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]).strip() or EXAMPLE
    print(f"\nQ: {question}\n")
    print(ask(question))
