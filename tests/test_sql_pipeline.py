"""
Tests for the SQL project: schema rules, the outlier step, the funnel, the
median trick, and the regression maths (checked against Python's statistics
module). Run from the project folder:

    python -m unittest discover -s tests -v
"""

import glob
import json
import math
import os
import re
import statistics
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "haraj_parser"))

import db                                         # noqa: E402
from build_db import (AIRBAG_DEPLOYED, INSTALMENTS_ONLY, RENTAL, VAT_EXCL,  # noqa: E402
                      VAT_INCL, bid_amounts)
from normalize import extract_mileage_km, normalize_text            # noqa: E402

SQL = os.path.join(ROOT, "sql")


def read_sql(name):
    with open(os.path.join(SQL, name), encoding="utf-8") as f:
        return f.read()


def toy_db(rows):
    """In-memory database with the real schema and the given listings."""
    conn = db.add_math_functions(__import__("sqlite3").connect(":memory:"))
    conn.executescript(read_sql("00_schema.sql"))
    conn.execute("INSERT INTO models VALUES (1, 'كامري', 'Camry', 'Toyota', 'Sedan', 'Japanese')")
    conn.execute("INSERT INTO cities VALUES (1, 'الرياض', 'Riyadh', 'Central')")
    conn.execute("INSERT INTO cities VALUES (2, 'جده', 'Jeddah', 'Western')")
    defaults = dict(model_id=1, city_id=1, seller_id=None, mileage_km=None, first_seen=1, last_seen=1)
    for i, r in enumerate(rows):
        row = {**defaults, "listing_id": str(i), **r}
        cols = ", ".join(row)
        conn.execute(f"INSERT INTO listings ({cols}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))
    return conn


class TestSchemaAndViews(unittest.TestCase):
    def test_clean_view_excludes_every_flag(self):
        flags = ["is_parts", "is_financing", "is_rental", "is_wanted", "is_sold",
                 "is_other_car", "has_major_flaw", "is_outlier"]
        rows = [dict(year=2020, price_sar=50000)] + [dict(year=2020, price_sar=50000, **{f: 1}) for f in flags]
        conn = toy_db(rows)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM clean_listings").fetchone()[0], 1)

    def test_clean_view_price_and_year_bounds(self):
        conn = toy_db([dict(year=2020, price_sar=4000), dict(year=1985, price_sar=30000),
                       dict(year=None, price_sar=30000), dict(year=2020, price_sar=None),
                       dict(year=2020, price_sar=30000)])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM clean_listings").fetchone()[0], 1)

    def test_negative_snapshot_price_rejected(self):
        conn = toy_db([dict(year=2020, price_sar=50000)])
        with self.assertRaises(Exception):
            conn.execute("INSERT INTO price_snapshots VALUES ('0', 1, 0)")


class TestOutlierStep(unittest.TestCase):
    def test_new_car_not_flagged_when_model_mostly_old(self):
        # many old cheap Camrys, two new expensive ones: the new ones are real
        rows = [dict(year=2008 + i % 4, price_sar=15000 + 500 * i) for i in range(20)]
        rows += [dict(year=2025, price_sar=115000), dict(year=2025, price_sar=120000)]
        conn = toy_db(rows)
        conn.executescript(read_sql("00b_flag_outliers.sql"))
        flagged = conn.execute("SELECT year FROM listings WHERE is_outlier = 1").fetchall()
        self.assertEqual(flagged, [])

    def test_junk_prices_flagged_both_directions(self):
        rows = [dict(year=2018, price_sar=60000 + 1000 * i) for i in range(6)]
        rows += [dict(year=2018, price_sar=9000), dict(year=2018, price_sar=400000)]
        conn = toy_db(rows)
        conn.executescript(read_sql("00b_flag_outliers.sql"))
        flagged = sorted(r[0] for r in conn.execute("SELECT price_sar FROM listings WHERE is_outlier = 1"))
        self.assertEqual(flagged, [9000, 400000])

    def test_rerun_resets_flags(self):
        conn = toy_db([dict(year=2018, price_sar=60000, is_outlier=1)])
        conn.executescript(read_sql("00b_flag_outliers.sql"))
        self.assertEqual(conn.execute("SELECT is_outlier FROM listings").fetchone()[0], 0)


class TestQueriesAgainstPython(unittest.TestCase):
    """Run the real queries on the real database and recompute in Python."""

    @classmethod
    def setUpClass(cls):
        if not os.path.exists(db.DB_PATH):
            raise unittest.SkipTest("Run build_db.py first")
        cls.conn = db.connect(read_only=True)

    def test_median_trick_matches_statistics_median(self):
        rows = self.conn.execute(read_sql("01_market_overview.sql")).fetchall()
        for model, *_rest in rows:
            prices = [p for (p,) in self.conn.execute(
                "SELECT price_sar FROM clean_listings c JOIN models m USING (model_id) WHERE m.name_en = ?",
                (model,))]
            sql_median = _rest[3]
            self.assertEqual(sql_median, round(statistics.median(prices)), model)

    def test_depreciation_regression_matches_python(self):
        ref_year = int(self.conn.execute(
            "SELECT strftime('%Y', MAX(last_seen), 'unixepoch') FROM listings").fetchone()[0])
        rows = self.conn.execute(read_sql("03_depreciation.sql")).fetchall()
        self.assertTrue(rows)
        for model, n, _years, pct, *_ in rows:
            pts = self.conn.execute(
                "SELECT year, price_sar FROM clean_listings c JOIN models m USING (model_id) "
                "WHERE m.name_en = ? AND year >= 2012", (model,)).fetchall()
            xs = [max(ref_year - y, 0) for y, _ in pts]
            ys = [math.log(p) for _, p in pts]
            slope = statistics.linear_regression(xs, ys).slope
            self.assertEqual(n, len(pts))
            self.assertAlmostEqual(pct, round(100 * (1 - math.exp(slope)), 1), places=1, msg=model)

    def test_funnel_adds_up_and_ends_at_clean_count(self):
        rows = self.conn.execute(read_sql("10_data_quality.sql")).fetchall()
        total = self.conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
        clean = self.conn.execute("SELECT COUNT(*) FROM clean_listings").fetchone()[0]
        self.assertEqual(sum(r[1] for r in rows), total)
        self.assertEqual(rows[0][3], total)
        self.assertEqual(rows[-1][1], clean)

    def test_every_query_runs(self):
        for name in sorted(os.listdir(SQL)):
            if name.endswith(".sql") and not name.startswith("00"):
                self.conn.execute(read_sql(name)).fetchall()


class TestPublicDatabaseIsAnonymised(unittest.TestCase):
    """The public database must contain no personal data and no copied ad text."""

    @classmethod
    def setUpClass(cls):
        if not os.path.exists(db.DB_PATH):
            raise unittest.SkipTest("Run build_db.py first")
        cls.conn = db.connect(read_only=True)

    def test_no_usernames_titles_links_or_dates(self):
        q = lambda s: self.conn.execute(s).fetchone()[0]
        self.assertEqual(q("SELECT COUNT(*) FROM sellers WHERE username NOT GLOB 'seller_[0-9]*'"), 0)
        self.assertEqual(q("SELECT COUNT(*) FROM listings WHERE title IS NOT NULL OR url IS NOT NULL "
                           "OR post_date IS NOT NULL"), 0)
        self.assertEqual(q("SELECT COUNT(*) FROM listings WHERE listing_id NOT GLOB 'L[0-9][0-9][0-9][0-9][0-9]'"), 0)

    def test_no_phone_numbers_anywhere(self):
        phone = re.compile(r"(?:\+?966|0)?5\d[\s-]?\d{3}[\s-]?\d{4}")
        for table in ("listings", "sellers", "cities", "models"):
            cols = [r[1] for r in self.conn.execute(f"PRAGMA table_info({table})") if r[2] == "TEXT"]
            for row in self.conn.execute(f"SELECT {', '.join(cols)} FROM {table}"):
                for value in row:
                    self.assertFalse(value and phone.search(value), f"{table}: {value!r}")

    def test_raw_text_not_left_in_the_file(self):
        raw_files = glob.glob(os.path.join(ROOT, "data", "raw", "*.json"))
        if not raw_files:
            self.skipTest("raw data not available (it is never published)")
        with open(raw_files[0], encoding="utf-8") as f:
            items = [i for v in json.load(f)["models"].values() for i in v]
        with open(db.DB_PATH, "rb") as f:
            blob = f.read()
        for item in items[:300]:
            self.assertNotIn(str(item["id"]).encode(), blob)
            if item.get("authorUsername") and len(item["authorUsername"]) >= 6:
                self.assertNotIn(item["authorUsername"].encode("utf-8"), blob)
            if len(item.get("title") or "") >= 12:
                self.assertNotIn(item["title"].encode("utf-8"), blob)

    def test_every_query_gives_the_same_answer_on_both_databases(self):
        if not os.path.exists(db.PRIVATE_DB_PATH):
            self.skipTest("private database only exists on the author's computer")
        private = db.connect(db.PRIVATE_DB_PATH, read_only=True)
        for name in sorted(os.listdir(SQL)):
            if not name.endswith(".sql") or name.startswith("00"):
                continue
            sql = read_sql(name)
            cur_pub, cur_priv = self.conn.execute(sql), private.execute(sql)
            cols = [d[0] for d in cur_pub.description]
            keep = [i for i, c in enumerate(cols) if c not in ("url", "listing_id")]
            pub = [tuple(r[i] for i in keep) for r in cur_pub.fetchall()]
            priv = [tuple(r[i] for i in keep) for r in cur_priv.fetchall()]
            self.assertEqual(pub, priv, name)


class TestTextRules(unittest.TestCase):
    def test_warranty_is_not_mileage(self):
        self.assertIsNone(extract_mileage_km("ضمان 5 سنوات او 100 الف كيلو"))
        self.assertIsNone(extract_mileage_km("ضمان حقيقي:\n5 سنوات أو 100,000 كم"))
        self.assertEqual(extract_mileage_km("الممشى 150 الف كم"), 150000)

    def test_vat_rental_instalment_patterns(self):
        n = normalize_text
        self.assertTrue(VAT_EXCL.search(n("السعر 120 الف بدون الضريبة")))
        self.assertTrue(VAT_INCL.search(n("السعر شامل الضريبة")))
        self.assertFalse(VAT_EXCL.search(n("السعر شامل الضريبة")))
        self.assertTrue(RENTAL.search(n("سوناتا للايجار اليومي")))
        self.assertTrue(INSTALMENTS_ONLY.search(n("اكسنت 2027 اقساط فقط")))
        self.assertFalse(INSTALMENTS_ONLY.search(n("كاش واقساط")))

    def test_bid_is_not_an_asking_price(self):
        n = normalize_text
        self.assertEqual(bid_amounts(n("السوم: واصل 19,500 ريال")), {19500})
        self.assertEqual(bid_amounts(n("السوم وصل 151 ولا في حد")), {151000})
        self.assertEqual(bid_amounts(n("سومه اقل من 93 لن ينظر لها")), set())   # a floor, not a bid
        self.assertEqual(bid_amounts(n("سوم اللوحات والتامين")), set())

    def test_deployed_airbag_is_major_damage(self):
        n = normalize_text
        self.assertTrue(AIRBAG_DEPLOYED.search(n("الإيرباق طالع")))
        self.assertTrue(AIRBAG_DEPLOYED.search(n("ضارب ايرباق")))
        self.assertFalse(AIRBAG_DEPLOYED.search(n("الايرباقات سليمه")))


if __name__ == "__main__":
    unittest.main()
