# Puts the repo root on sys.path so tests can `import trials_agent`
# and load eval/evaluate.py, without needing an install step.
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
