"""
haraj_scraper.py
----------------
Fetches marketplace listings (cars, GPUs, electronics, general items) from
Haraj's GraphQL search API.

The query/schema below were captured from a real browser request to
https://graphql.haraj.com.sa/?queryName=search  (the public listings search).
Search does NOT require logging in, so no auth token is used by default.
If Haraj ever starts requiring one, set the HARAJ_TOKEN environment variable
and it will be sent as a Bearer token.

If Haraj changes its schema, re-capture the request (DevTools -> Network ->
filter "graphql", queryName=search) and update SEARCH_QUERY / _normalize_node.
"""

import html
import json
import os
import re
import time

import requests

# clientId is just a per-browser identifier (not a credential). You can keep
# this one or override it with the HARAJ_CLIENT_ID env var.
CLIENT_ID = os.environ.get("HARAJ_CLIENT_ID", "TOgX90xU-7pZo-GaAi-C9DY-xeJrYT2ex9Pjv3")
CLIENT_VERSION = os.environ.get("HARAJ_VERSION", "N0.0.1 , 2026-06-25 13/")

ENDPOINT = "https://graphql.haraj.com.sa/"

RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_RETRIES = 3

# Lean version of Haraj's real Search query - works for ALL sections on Haraj.
SEARCH_QUERY = """
query Search($search: String!, $city: String, $tags: [String], $page: Int, $limit: Int) {
  search(search: $search, city: $city, tags: $tags, page: $page, limit: $limit) {
    items {
      id
      title
      URL
      bodyTEXT
      city
      authorUsername
      postDate
      tags
      price { formattedPrice }
      imagesList
      carInfo { model mileage fuel gear }
    }
    pageInfo { hasNextPage }
  }
}
"""

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "*/*",
    "Origin": "https://haraj.com.sa",
    "Referer": "https://haraj.com.sa/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
}


def _session():
    s = requests.Session()
    s.headers.update(HEADERS)
    s.cookies.set("CLIENT_ID", CLIENT_ID, domain=".haraj.com.sa")
    token = os.environ.get("HARAJ_TOKEN")
    if token:
        s.headers["Authorization"] = f"Bearer {token}"
    return s


def _post_with_retry(sess, params, payload, timeout=20, max_retries=MAX_RETRIES):
    """POST with exponential backoff on transient 429/5xx/network errors."""
    last_err = None
    for attempt in range(max_retries):
        try:
            resp = sess.post(ENDPOINT, params=params, json=payload, timeout=timeout)
            if resp.status_code in RETRY_STATUSES and attempt < max_retries - 1:
                time.sleep(1.5 * (2 ** attempt))
                continue
            return resp
        except requests.RequestException as e:
            last_err = e
            if attempt < max_retries - 1:
                time.sleep(1.5 * (2 ** attempt))
                continue
            raise
    raise last_err  # pragma: no cover


def _to_int(value):
    """Pull an integer out of numbers or strings like '13,000', '١٣٬٠٠٠', '150 ألف'."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    s = str(value).translate({ord(a): ord(b) for a, b in zip("٠١٢٣٤٥٦٧٨٩", "0123456789")})
    has_k = bool(re.search(r"(الف|ألف|\bk\b)", s, re.IGNORECASE))
    if has_k:  # "150 ألف" -> take the number before the word, then *1000
        s = re.split(r"الف|ألف|\bk\b", s, flags=re.IGNORECASE)[0]
    digits = re.sub(r"\D", "", s)  # strip commas, Arabic separators, spaces, currency
    if not digits:
        return None
    n = int(digits)
    return n * 1000 if has_k else n


def _abs_url(url):
    if not url:
        return None
    if url.startswith("http"):
        return url
    return "https://haraj.com.sa" + (url if url.startswith("/") else "/" + url)


def _mileage_to_km(value):
    """carInfo.mileage is usually in *thousands* of km (27 -> 27,000).
    If it's already a big number, assume it's real km and leave it."""
    if value is None:
        return None
    try:
        v = int(value)
    except (TypeError, ValueError):
        return None
    if v < 5:          # 0-4 means the seller left it empty, not "4,000 km"
        return None
    return v * 1000 if v < 1000 else v


def _clean_text(s):
    """Unescape HTML entities (&bull;, &ndash;, &amp;) that Haraj includes in bodyTEXT."""
    if not s:
        return ""
    return html.unescape(str(s)).strip()


def _normalize_node(node: dict) -> dict:
    """Map a raw Haraj search item to the shape normalize.parse_listing expects."""
    car = node.get("carInfo") or {}
    price_obj = node.get("price")
    structured_price = None
    if isinstance(price_obj, dict):
        structured_price = _to_int(price_obj.get("formattedPrice"))
        if structured_price is not None and structured_price <= 0:
            structured_price = None
    post_date = node.get("postDate")
    try:
        post_date = int(post_date) if post_date is not None else None
    except (TypeError, ValueError):
        post_date = None
    return {
        "id": node.get("id"),
        "title": _clean_text(node.get("title")),
        "description": _clean_text(node.get("bodyTEXT")),
        "city": node.get("city"),
        "author": node.get("authorUsername"),
        "url": _abs_url(node.get("URL")),
        "price": structured_price,                   # often filled for electronics, rarely for cars
        "year": car.get("model"),                    # carInfo.model holds the model YEAR (cars only)
        "mileage_km": _mileage_to_km(car.get("mileage")),
        "date": post_date,
        "post_date": post_date,
        "tags": node.get("tags") or [],
        "images": node.get("imagesList") or [],      # full-size photo URLs
        "gear": car.get("gear"),                     # e.g. "AUTO" / "MANUAL"
        "fuel": car.get("fuel"),                     # e.g. "GASOLINE" / "DIESEL"
    }


def fetch_listings(query, city=None, tags=None, max_results=60,
                   limit=20, pause=0.8, timeout=20, debug=False):
    """Scrape up to `max_results` listings matching `query`.

    `tags` can restrict the section, e.g. tags=["حراج السيارات"] for cars or
    tags=["ملحقات كمبيوتر"] for GPUs/PC parts. Default None searches all of Haraj.
    Returns a list of raw dicts (NOT yet parsed by normalize.parse_listing).
    """
    sess = _session()
    params = {"queryName": "search", "clientId": CLIENT_ID, "version": CLIENT_VERSION}
    results = []
    seen_ids = set()
    # Haraj pages are effectively 1-indexed: page 0 returns the same items as
    # page 1, so starting at 0 made the loop stop after ~20 results ("only
    # duplicates came back"). Starting at 1 fixes pagination.
    page = 1
    while len(results) < max_results:
        payload = {
            "query": SEARCH_QUERY,
            "variables": {
                "search": query,
                "city": city,
                "tags": tags,
                "page": page,
                "limit": limit,
            },
        }
        resp = _post_with_retry(sess, params, payload, timeout=timeout)
        if debug and page == 0:
            print(f"[debug] POST {resp.url}")
            print(f"[debug] HTTP {resp.status_code}")
            print(f"[debug] sent variables: {payload['variables']}")
            print("[debug] response (first 1200 chars):")
            print(resp.text[:1200])
            print("[debug] ----------------------------------------")
        resp.raise_for_status()
        data = resp.json()
        if "errors" in data:
            raise RuntimeError(f"GraphQL errors: {data['errors']}")
        search = (data.get("data") or {}).get("search") or {}
        items = search.get("items") or []
        if not items:
            break
        new = [n for n in items if n.get("id") not in seen_ids]
        for n in new:
            seen_ids.add(n.get("id"))
        results.extend(_normalize_node(n) for n in new)
        if not new:  # only duplicates came back -> stop
            break
        if not (search.get("pageInfo") or {}).get("hasNextPage"):
            break
        page += 1
        time.sleep(pause)  # be polite
    return results[:max_results]


def load_sample(path="sample_listings.json"):
    """Offline source so the pipeline runs without touching Haraj."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------- #
# Comments / auction bids
# --------------------------------------------------------------------------- #
# Many Haraj listings have no price in the body - the "price" is the live
# bidding (السوم) happening in the comments. Comments are public; no login needed.

COMMENTS_QUERY = """
query Comments($postId: Int!, $page: Int, $token: String, $oldestFirst: Boolean) {
  comments(postId: $postId, page: $page, token: $token, oldestFirst: $oldestFirst) {
    items { body isReply status date authorUsername }
    pageInfo { hasNextPage }
  }
}
"""


def fetch_comments(post_id, max_pages=3, pause=0.5, timeout=20, include_meta=False):
    """Return top-level comments for a listing.

    When `include_meta=True`, returns dicts `{"body": ..., "author": ..., "date": ...}`
    so callers can skip comments posted by the listing's own seller.
    When `include_meta=False` (default, backwards compatible), returns strings.
    """
    sess = _session()
    params = {"queryName": "comments", "clientId": CLIENT_ID, "version": CLIENT_VERSION}
    token = os.environ.get("HARAJ_TOKEN")  # optional; comments are public
    out = []
    try:
        pid = int(post_id)
    except (TypeError, ValueError):
        return out
    for page in range(max_pages):
        payload = {
            "query": COMMENTS_QUERY,
            "variables": {"postId": pid, "page": page, "token": token, "oldestFirst": True},
        }
        resp = _post_with_retry(sess, params, payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        if "errors" in data:
            break
        c = (data.get("data") or {}).get("comments") or {}
        for it in (c.get("items") or []):
            if it.get("isReply"):
                continue  # replies are usually chatter, not fresh bids
            body = _clean_text(it.get("body"))
            if body:
                if include_meta:
                    out.append({
                        "body": body,
                        "author": it.get("authorUsername"),
                        "date": it.get("date"),
                    })
                else:
                    out.append(body)
        if not (c.get("pageInfo") or {}).get("hasNextPage"):
            break
        time.sleep(pause)
    return out
