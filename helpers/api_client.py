"""
helpers/api_client.py
=====================
Job: talk to the ClinicalTrials.gov API and bring back every trial that matches
our scope (the scope is defined in config.py).

Why this is more than a single request:
    The API hands results back one "page" at a time. Each response includes a
    "nextPageToken" — think of it as a bookmark that says "ask again with this
    to get the next page." We keep asking until there is no bookmark left; by
    then we have collected everything.
"""

import requests

import config


def fetch_one_page(page_token=None):
    """
    Ask the API for ONE page of trials.

    page_token : the bookmark from the previous page (None for the first page).
    returns    : the API's raw JSON response, as a Python dictionary.
    """
    params = {
        "query.cond": config.build_condition_query(),       # breast OR pancreatic
        "filter.advanced": config.build_advanced_filter(),  # phase + type + start date
        "pageSize": config.PAGE_SIZE,                        # how many trials per page
        "countTotal": "true",                               # also tell us the grand total
        "format": "json",
    }

    # Every page after the first needs the bookmark from the page before it.
    if page_token:
        params["pageToken"] = page_token

    response = requests.get(config.API_URL, params=params, timeout=60)
    response.raise_for_status()   # if the API returned an error, stop loudly here
    return response.json()


def fetch_all_trials():
    """
    Page through the API until there are no pages left, collecting every trial.

    returns : a list of raw trial dictionaries, exactly as the API sent them.
    """
    all_trials = []
    page_token = None   # start with no bookmark -> first page

    while True:
        page = fetch_one_page(page_token)

        # Add this page's trials onto our growing list.
        all_trials.extend(page.get("studies", []))

        # Print progress so a long download doesn't look frozen.
        total = page.get("totalCount", "?")
        print(f"   fetched {len(all_trials)} / {total} trials")

        # Grab the bookmark for the next page. No bookmark means we are done.
        page_token = page.get("nextPageToken")
        if not page_token:
            break

    return all_trials
