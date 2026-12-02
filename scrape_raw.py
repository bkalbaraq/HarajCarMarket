"""
scrape_raw.py
-------------
Collects a fresh snapshot of Haraj car listings for the 10 models in
data/reference.json and saves the raw API items to data/raw/<date>_haraj_cars.json.

Run it again on a later day, then run build_db.py: listings seen in both
snapshots get two rows in price_snapshots, so sql/11_price_changes.sql can show
which sellers raised or cut their asking price.

Usage:
    python scrape_raw.py              # ~240 listings per model, polite 1 s pauses
    python scrape_raw.py --pages 5    # fewer pages per search (faster)
"""

import argparse
import datetime as dt
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "haraj_parser"))

from haraj_scraper import (  # noqa: E402
    CLIENT_ID, CLIENT_VERSION, SEARCH_QUERY, _post_with_retry, _session,
)
from pipeline import all_spellings  # noqa: E402


CARS_TAG = "حراج السيارات"


def fetch_raw(sess, term, max_pages, pause=1.0):
    """Return raw API items for one search term (pages start at 1 on Haraj)."""
    params = {"queryName": "search", "clientId": CLIENT_ID, "version": CLIENT_VERSION}
    items, seen, empty_pages = [], set(), 0
    for page in range(1, max_pages + 1):
        payload = {"query": SEARCH_QUERY, "variables": {
            "search": term, "city": None, "tags": [CARS_TAG], "page": page, "limit": 20}}
        resp = _post_with_retry(sess, params, payload)
        resp.raise_for_status()
        data = resp.json()
        if "errors" in data:
            raise RuntimeError(f"GraphQL errors for {term!r}: {data['errors']}")
        search = (data.get("data") or {}).get("search") or {}
        batch = search.get("items") or []
        new = [n for n in batch if n.get("id") not in seen]
        seen.update(n.get("id") for n in new)
        items.extend(new)
        if not batch:
            break
        empty_pages = empty_pages + 1 if not new else 0
        if empty_pages >= 2 or not (search.get("pageInfo") or {}).get("hasNextPage"):
            break
        time.sleep(pause)
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=12, help="pages for the main spelling (20 ads per page)")
    ap.add_argument("--alt-pages", type=int, default=4, help="pages for each alternative spelling")
    args = ap.parse_args()

    with open(os.path.join(HERE, "data", "reference.json"), encoding="utf-8") as f:
        models = [m["search_term"] for m in json.load(f)["models"]]

    sess = _session()
    out = {"scraped_at": int(time.time()),
           "source": f"graphql.haraj.com.sa search (tags: {CARS_TAG})",
           "models": {}}
    for term in models:
        by_id = {}
        spellings = all_spellings(term)
        for i, spelling in enumerate(spellings[:3]):
            pages = args.pages if i == 0 else args.alt_pages
            for item in fetch_raw(sess, spelling, pages):
                by_id[item["id"]] = item
            time.sleep(1.0)
        out["models"][term] = list(by_id.values())
        print(f"{term}: {len(by_id)} listings")

    os.makedirs(os.path.join(HERE, "data", "raw"), exist_ok=True)
    path = os.path.join(HERE, "data", "raw", f"{dt.date.today().isoformat()}_haraj_cars.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(f"Saved {sum(len(v) for v in out['models'].values())} listings to {path}")


if __name__ == "__main__":
    main()
