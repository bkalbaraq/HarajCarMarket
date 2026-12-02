"""
pipeline.py
-----------
Search-term helpers used when cleaning a car search: the model name behind a
query, its other spellings, and tagging listings that are for a different car.
"""

import re

from normalize import is_searched_item, normalize_text, spelling_variants


def model_hint_from_query(query: str) -> str:
    """The model name in a search query, without any 4-digit model year."""
    return re.sub(r"\s*\b(?:19[8-9]\d|20[0-3]\d)\b\s*", " ", query).strip() or query


def all_spellings(query: str) -> list:
    """The search term plus its other spellings (Arabic and English), without duplicates."""
    base = model_hint_from_query(query)
    names, seen = [], set()
    for name in spelling_variants(base, category="cars"):
        key = normalize_text(name)
        if key not in seen:
            seen.add(key)
            names.append(name)
    return names


def tag_other_cars(listings, model_hint, spellings):
    """Mark listings that matched the search but are for a different car."""
    for l in listings:
        ok, why = is_searched_item(l.get("title", ""), l.get("description", ""), spellings, category="cars")
        if ok:
            l["model"] = l["group_key"] = model_hint
        else:
            l["model"] = l["group_key"] = None
            l["other_car"] = l["other_item"] = True
            l["other_reason"] = why
    return listings
