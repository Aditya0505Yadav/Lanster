"""
The citation check.

After the model writes its answer, we check in plain code that every NCT id it
cited was really one the tools returned. If it invented an id, we append a
warning. A code check is cheaper and more reliable than asking a second model
to police the first.
"""
import re


def validate(answer, trials):
    retrieved = {t["nct_id"] for t in trials}
    invalid = set(re.findall(r"NCT\d+", answer)) - retrieved
    if invalid:
        answer += "\n\n[warning: cited ids not in the data: " + ", ".join(invalid) + "]"
    return answer
