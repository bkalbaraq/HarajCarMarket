"""
dashboard.py - Streamlit dashboard for the Haraj used-car SQL analysis.

Every chart and table here comes from a query in the sql/ folder, so the
dashboard and FINDINGS.md always show the same numbers.

Run:
    streamlit run dashboard.py
"""

import os

import pandas as pd
import streamlit as st

import db

HERE = os.path.dirname(os.path.abspath(__file__))
SQL_DIR = os.path.join(HERE, "sql")

st.set_page_config(page_title="Haraj Used-Car Market (SQL)", layout="wide")


# Uses the full local database if it exists (adds Haraj links to the deals
# table), otherwise the anonymised public one.
USING_PRIVATE = os.path.exists(db.PRIVATE_DB_PATH)


@st.cache_resource
def get_conn():
    # read-only connection for the SQL box
    return db.connect(db.PRIVATE_DB_PATH if USING_PRIVATE else db.DB_PATH, read_only=True)


def run_file(name):
    with open(os.path.join(SQL_DIR, name), encoding="utf-8") as f:
        return pd.read_sql_query(f.read(), get_conn())


def run_sql(sql):
    return pd.read_sql_query(sql, get_conn())


def show(df, **extra_config):
    """Table with thousands separators on money / mileage columns."""
    config = {c: st.column_config.NumberColumn(format="localized")
              for c in df.columns if any(k in c for k in ("price_sar", "_km", "avg_similar"))}
    config.update(extra_config)
    st.dataframe(df, hide_index=True, width="stretch", column_config=config)


def ci_chart(df, label_col, value_col, x_title):
    """Horizontal bars with 95% confidence-interval whiskers (Vega-Lite)."""
    spec = {
        "height": 40 * len(df) + 40,
        "layer": [
            {"mark": {"type": "bar", "opacity": 0.85},
             "encoding": {"y": {"field": label_col, "type": "nominal", "sort": None, "title": None,
                                "axis": {"labelLimit": 320}},
                          "x": {"field": value_col, "type": "quantitative", "title": x_title}}},
            {"mark": {"type": "rule", "strokeWidth": 2},
             "encoding": {"y": {"field": label_col, "type": "nominal", "sort": None},
                          "x": {"field": "ci_low", "type": "quantitative"},
                          "x2": {"field": "ci_high"}}},
        ],
    }
    st.vega_lite_chart(df, spec, width="stretch")


st.title("Haraj Used-Car Market - SQL Analysis")
meta = run_sql("""
    SELECT (SELECT COUNT(*) FROM listings)        AS n,
           (SELECT COUNT(*) FROM car_listings)    AS cars,
           (SELECT COUNT(*) FROM clean_listings)  AS clean,
           (SELECT date(MIN(first_seen), 'unixepoch') FROM listings) AS first_scrape,
           (SELECT date(MAX(last_seen),  'unixepoch') FROM listings) AS last_scrape
""").iloc[0]
st.caption(
    f"{meta.n:,} public Haraj listings for 10 models · {meta.cars:,} whole-car ads · "
    f"{meta.clean:,} analysis-ready · scraped {meta.first_scrape} to {meta.last_scrape}. "
    "Prices are sellers' asking prices (incl. VAT), not sale prices. Error bars = approx. 95% CI. "
    + ("Data: full local database (private)." if USING_PRIVATE else "Data: anonymised public database.")
)

tabs = st.tabs(["Market overview", "Depreciation", "What moves the price", "Deals & changes",
                "Data quality", "SQL"])

with tabs[0]:
    st.subheader("Typical price per model")
    show(run_file("01_market_overview.sql"))
    st.subheader("Average asking price by model year")
    by_year = run_file("02_price_by_model_year.sql")
    models = sorted(by_year["model"].unique())
    picked = st.multiselect("Models", models, default=["Accent", "Camry", "Elantra", "Land Cruiser"])
    chart = (by_year[by_year["model"].isin(picked)]
             .pivot(index="year", columns="model", values="avg_price_sar").sort_index())
    st.line_chart(chart, y_label="Avg asking price (SAR)", x_label="Model year")
    with st.expander("Table"):
        show(by_year)

with tabs[1]:
    st.subheader("Value lost per year of age (log-linear fit in SQL)")
    dep = run_file("03_depreciation.sql")
    ci_chart(dep, "model", "pct_value_lost_per_year", "% of value lost per year")
    show(dep)
    st.subheader("Same body type, different origin")
    org = run_file("06_body_origin_retention.sql")
    org["group"] = org["body_type"] + " · " + org["origin"]
    ci_chart(org, "group", "pct_value_lost_per_year", "% of value lost per year")
    show(org.drop(columns="group"))

with tabs[2]:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Mileage (vs same model & year)")
        mb = run_file("08_mileage_effect.sql")
        ci_chart(mb, "mileage_band", "pct_vs_same_model_year", "% vs same model & year")
        show(mb)
    with c2:
        st.subheader("Region (vs same model & year elsewhere)")
        reg = run_file("04_region_prices.sql")
        ci_chart(reg, "region", "pct_vs_other_regions", "% vs other regions")
        show(reg)
    st.subheader("Trim and spec origin (read from the JSON specs column)")
    sp = run_file("07_spec_premiums_json.sql")
    sp["label"] = sp["attribute"] + ": " + sp["value"]
    ci_chart(sp, "label", "pct_vs_similar_cars", "% vs similar cars")
    show(sp.drop(columns="label"))
    st.subheader("Businesses vs individuals")
    show(run_file("09_sellers.sql"))

with tabs[3]:
    st.subheader("Listings priced furthest below similar cars (worth checking)")
    deals = run_file("05_deal_ranking.sql")
    if deals["url"].isna().all():            # public database has no links
        deals = deals.drop(columns="url")
    show(deals, url=st.column_config.LinkColumn("Haraj link"))
    st.subheader("Asking-price changes between scrapes")
    pc = run_file("11_price_changes.sql")
    if pc.empty:
        st.info("Only one scrape so far. Run scrape_raw.py on a later day, then build_db.py.")
    else:
        if pc["url"].isna().all():
            pc = pc.drop(columns="url")
        show(pc, url=st.column_config.LinkColumn("Haraj link"))

with tabs[4]:
    st.subheader("From raw scrape to analysis-ready data")
    dq = run_file("10_data_quality.sql")
    st.bar_chart(dq.set_index("step")["listings"], horizontal=True)
    show(dq)
    st.subheader("Are ads without a price different cars?")
    show(run_file("12_priced_vs_unpriced.sql"))

with tabs[5]:
    st.subheader("SQL (read-only)")
    st.caption("Tables: listings, models, cities, sellers, price_snapshots · "
               "views: car_listings, clean_listings")
    default = ("SELECT m.name_en, ci.region, COUNT(*) AS n, ROUND(AVG(c.price_sar)) AS avg_price\n"
               "FROM clean_listings c\nJOIN models m ON m.model_id = c.model_id\n"
               "JOIN cities ci ON ci.city_id = c.city_id\nGROUP BY 1, 2\nORDER BY n DESC\nLIMIT 20;")
    sql = st.text_area("SQL", default, height=180)
    if st.button("Run"):
        try:
            show(run_sql(sql))
        except Exception as e:
            st.error(str(e))
