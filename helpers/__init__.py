"""
helpers/
========
Small, reusable building blocks that each do ONE job.

The idea: the big scripts (like ingest.py) stay short and easy to read because
they hand the fiddly work to these helpers. Coming in step 2:

    - api_client.py  -> talks to ClinicalTrials.gov (fetch the trials)
    - database.py    -> creates, opens and queries the SQLite file

This __init__.py just marks the folder as a Python package, so other files can
write `from helpers.database import ...`. It is empty of logic on purpose.
"""
