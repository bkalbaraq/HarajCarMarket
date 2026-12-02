"""
build_db.py
-----------
ETL step: raw Haraj snapshots (data/raw/*.json) -> data/haraj_market.db

1. Extract  - read each raw snapshot (items exactly as Haraj's search API returned them)
2. Clean    - parse the Arabic title/description with the parser in haraj_parser/
              (price, year, mileage, specs, flaws, parts / financing / wanted ads,
              reposts, ads for a different car), then apply a few project rules:
              VAT normalisation, rentals, instalments-only ads, and a price that
              is really the mileage
3. Load     - write the relational schema in sql/00_schema.sql, then run the SQL
              cleaning step sql/00b_flag_outliers.sql
4. Publish  - copy the database and anonymise the copy with sql/00c_anonymise.sql

Outputs:
    data/private/haraj_market_full.db   full data, local only (gitignored)
    data/haraj_market.db                anonymised public copy, used by every query

Usage:
    python build_db.py
"""

import glob
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "haraj_parser"))

from haraj_scraper import _normalize_node                                    # noqa: E402
from normalize import deduplicate_reposts, normalize_text, parse_listing    # noqa: E402
from pipeline import all_spellings, model_hint_from_query, tag_other_cars    # noqa: E402

import db                                                  # noqa: E402

RAW_DIR = os.path.join(HERE, "data", "raw")
REFERENCE_PATH = os.path.join(HERE, "data", "reference.json")
SQL_DIR = os.path.join(HERE, "sql")

# ---- project-specific text rules (applied on normalize_text() output) ----------
VAT_EXCL = re.compile(r"(?:بدون|غير\s*شامل|ما\s*يشمل|لا\s*يشمل)\s*(?:ال)?ضريب|\+\s*(?:ال)?ضريب|(?:ال)?ضريبه\s*(?:غير\s*شامل|علي\s*المشتري)")
VAT_INCL = re.compile(r"(?:شامل|يشمل|مع)\s*(?:ال)?ضريب")
RENTAL = re.compile(r"للايجار|للتاجير|ايجار\s*(?:يومي|شهري|اسبوعي)|تاجير\s*سيارات")
INSTALMENTS_ONLY = re.compile(r"(?:اقساط|تقسيط|بالتقسيط|بالاقساط)\s*فقط|اقساط\s*تمليك|تمليك\s*اقساط")
BUSINESS_NAME = re.compile(r"معرض|للسيارات|السيارات|شركه|شركة|مؤسسه|مؤسسة|كارز|موتورز|cars|motors|auto", re.I)
# "السوم 20500" / "السوم واصل 78 الف" = the highest bid so far, not the asking price.
BID_AMOUNT = re.compile(
    r"(?:ال)?سوم(?:ه|ها|ات)?\s*[:(]*\s*(?:واصل|وصل(?:\s*اليوم)?|عليها|ف(?:ي)?\s*المعارض|بالمعارض)?"
    r"\s*[:(]*\s*(\d[\d,.]*)\s*(الف|k)?")
# Deployed airbags mean a real crash: "الايرباق طالع", "ايرباقات مفتوحه", "ضارب ايرباق".
AIRBAG_DEPLOYED = re.compile(
    r"(?:ال)?(?:ايرباق|ايرباج|airbag)(?:ات|s)?\s*(?:طالع|طالعه|طالعات|مفتوح|مفتوحه|مفتوحات|ضارب|ضاربه|منفجر|فاتح|فاتحه)"
    r"|(?:طالع|طالعه|مفتوح|مفتوحه|ضارب|ضاربه|فاتح)\s*(?:ال)?(?:ايرباق|ايرباج|airbag)", re.I)
VAT_RATE = 1.15


def bid_amounts(text):
    """Every amount quoted as a current bid in the ad, in riyals."""
    out = set()
    for num, thousand in BID_AMOUNT.findall(text):
        try:
            value = float(num.replace(",", "").rstrip("."))
        except ValueError:
            continue
        if thousand or value < 1000:
            value *= 1000
        out.add(int(round(value)))
    return out
# Words that mean "this is a different vehicle" for a specific search, which the
# general parser doesn't know (a Mitsubishi pickup is not a Pajero).
NOT_THIS_MODEL = {
    "باجيرو": re.compile(r"غمار|بيك\s*اب|l200|ال\s*200", re.I),       # Mitsubishi pickup
    "لاندكروزر": re.compile(r"برادو|prado", re.I),                      # Prado is a smaller, cheaper model
}


def load_raw_runs():
    """Each raw file: {"scraped_at": unix, "models": {search_term: [api items]}}."""
    runs = []
    for path in sorted(glob.glob(os.path.join(RAW_DIR, "*.json"))):
        with open(path, encoding="utf-8") as f:
            runs.append(json.load(f))
    if not runs:
        raise SystemExit(f"No raw files found in {RAW_DIR}")
    return sorted(runs, key=lambda r: r["scraped_at"])


def parse_search(term, api_items):
    """Parse one search's items, drop reposts and tag ads for a different car."""
    listings = [parse_listing(_normalize_node(n), category="cars") for n in api_items]
    listings, _ = deduplicate_reposts(listings)
    return tag_other_cars(listings, model_hint_from_query(term), all_spellings(term))


def to_row(l, term, model_id, scraped_at):
    """Turn one parsed listing into a row for the listings table."""
    text = normalize_text(f"{l.get('title') or ''}\n{l.get('description') or ''}")
    flags = l.get("flags") or {}
    red = flags.get("red_flags") or []
    on_topic = not (l.get("other_car") or l.get("other_item"))
    if term in NOT_THIS_MODEL and NOT_THIS_MODEL[term].search(normalize_text(l.get("title") or "")):
        on_topic = False

    price = l.get("price_sar")
    mileage = l.get("mileage_km")
    if price and mileage and price == mileage:        # "ماشي 20 الف" read as the price too
        price = None
    is_bid_price = int(bool(price) and price in bid_amounts(text))
    stated = price
    vat = "excl" if VAT_EXCL.search(text) else "incl" if VAT_INCL.search(text) else None
    if price and vat == "excl":
        price = int(round(price * VAT_RATE))           # compare every ad on a VAT-included basis

    specs = l.get("specs") or {}
    return dict(
        listing_id=str(l["id"]),
        model_id=model_id if on_topic else None,
        city=l.get("city"),
        author=l.get("author"),
        year=l.get("year"),
        mileage_km=mileage,
        price_sar=price,
        price_stated_sar=stated,
        is_bid_price=is_bid_price,
        vat_status=vat,
        gearbox=specs.get("gearbox"),
        fuel=specs.get("fuel"),
        trim=specs.get("trim"),
        specs_json=json.dumps(specs, ensure_ascii=False),
        condition_tier=l.get("condition_tier"),
        has_major_flaw=int(bool(flags.get("has_major_flaw")) or bool(AIRBAG_DEPLOYED.search(text))),
        has_minor_flaw=int(any(f.get("severity") == "moderate" and f.get("kind") != "mileage" for f in red)),
        is_parts=int(bool(l.get("is_parts"))),
        is_financing=int(bool(l.get("is_financing")) or bool(INSTALMENTS_ONLY.search(text))),
        is_rental=int(bool(RENTAL.search(text))),
        is_wanted=int(bool(l.get("is_wtb"))),
        is_sold=int(bool(l.get("is_sold"))),
        is_other_car=int(not on_topic),
        title=l.get("title"),
        url=l.get("url"),
        post_date=l.get("post_date"),
        first_seen=scraped_at,
        last_seen=scraped_at,
    )


def collect_rows(runs, model_ids):
    """Merge all runs: one row per listing (latest details) + one price snapshot per run."""
    final, snapshots = {}, []
    for run in runs:
        this_run = {}
        for term, items in run["models"].items():
            for l in parse_search(term, items):
                row = to_row(l, term, model_ids[term], run["scraped_at"])
                old = this_run.get(row["listing_id"])
                # The same ad can come back for two searches (e.g. Yukon and Tahoe):
                # keep the search it really matched.
                if old is None or (old["is_other_car"] and not row["is_other_car"]):
                    this_run[row["listing_id"]] = row
        for lid, row in this_run.items():
            if lid in final:
                row["first_seen"] = final[lid]["first_seen"]
            final[lid] = row
            if row["price_sar"]:
                snapshots.append((lid, run["scraped_at"], row["price_sar"]))
    return final, snapshots


def main():
    with open(REFERENCE_PATH, encoding="utf-8") as f:
        ref = json.load(f)
    model_ids = {m["search_term"]: m["model_id"] for m in ref["models"]}
    rows, snapshots = collect_rows(load_raw_runs(), model_ids)

    os.makedirs(os.path.dirname(db.PRIVATE_DB_PATH), exist_ok=True)
    for path in (db.PRIVATE_DB_PATH, db.DB_PATH):
        if os.path.exists(path):
            os.remove(path)
    conn = db.connect(db.PRIVATE_DB_PATH)
    with open(os.path.join(SQL_DIR, "00_schema.sql"), encoding="utf-8") as f:
        conn.executescript(f.read())

    conn.executemany(
        "INSERT INTO models VALUES (:model_id, :search_term, :name_en, :make, :body_type, :origin)",
        ref["models"])
    conn.executemany(
        "INSERT INTO cities VALUES (:city_id, :name_ar, :name_en, :region)", ref["cities"])
    city_ids = {c["name_ar"]: c["city_id"] for c in ref["cities"]}
    seller_ids = {}

    for row in rows.values():
        name = row.pop("city")
        if name and name not in city_ids:
            cur = conn.execute("INSERT INTO cities (name_ar, name_en, region) VALUES (?, ?, 'Unknown')",
                               (name, name))
            city_ids[name] = cur.lastrowid
        row["city_id"] = city_ids.get(name)

        user = row.pop("author")
        if user and user not in seller_ids:
            cur = conn.execute("INSERT INTO sellers (username, is_business_name) VALUES (?, ?)",
                               (user, int(bool(BUSINESS_NAME.search(user)))))
            seller_ids[user] = cur.lastrowid
        row["seller_id"] = seller_ids.get(user)

    cols = list(next(iter(rows.values())).keys())
    conn.executemany(
        f"INSERT INTO listings ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})",
        list(rows.values()))
    conn.executemany("INSERT INTO price_snapshots VALUES (?, ?, ?)", snapshots)

    with open(os.path.join(SQL_DIR, "00b_flag_outliers.sql"), encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()

    q = lambda s: conn.execute(s).fetchone()[0]
    print(f"Runs: {len(load_raw_runs())} | listings: {q('SELECT COUNT(*) FROM listings')} | "
          f"car ads: {q('SELECT COUNT(*) FROM car_listings')} | "
          f"clean: {q('SELECT COUNT(*) FROM clean_listings')} | "
          f"outliers flagged: {q('SELECT SUM(is_outlier) FROM listings')} | "
          f"price snapshots: {q('SELECT COUNT(*) FROM price_snapshots')}")
    conn.close()

    # ---- public, anonymised copy ------------------------------------------
    shutil.copyfile(db.PRIVATE_DB_PATH, db.DB_PATH)
    pub = db.connect(db.DB_PATH)
    with open(os.path.join(SQL_DIR, "00c_anonymise.sql"), encoding="utf-8") as f:
        pub.executescript(f.read())
    pub.commit()
    pub.execute("VACUUM")          # rewrite the file so deleted text can't be recovered
    pub.close()
    print(f"Private DB: {db.PRIVATE_DB_PATH}\nPublic DB:  {db.DB_PATH}")


if __name__ == "__main__":
    main()
