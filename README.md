# Haraj Used-Car Market Analysis

Analysis of used-car listings on Haraj (حراج), Saudi Arabia's largest classifieds site.
Public listings for 10 popular models are scraped, cleaned from Arabic free text, loaded
into a relational SQLite database and analysed with SQL. A gradient-boosting model
predicts asking prices, and a Streamlit dashboard presents the results.

2,593 listings · 10 models · 1,654 whole-car ads · 583 analysis-ready after cleaning

## Results

Details and caveats are in [FINDINGS.md](FINDINGS.md).

- 22.5% of search results are usable for price analysis. A quarter are parts ads, 61% of
  whole-car ads have no asking price, and 94 apparent prices were the current bid (السوم).
- Land Cruiser loses about 6% of its value per year (95% CI 4.8–7.7%), slower than every
  Korean and American model in the sample. Tahoe loses about 13.7% per year.
- Within the same model and year, "full option" ads ask about 15% more, and cars over
  300k km about 7% less. Saudi, GCC and imported specs show no detectable difference.
- A gradient-boosting model predicts the asking price with a median error of 11.7%
  (mean 17.7%, R² 0.93 on log price), using 5-fold cross-validation grouped by seller.
  Age, model and mileage carry almost all of the signal.

![Depreciation](docs/depreciation.png)

## Pipeline

```
scrape_raw.py   Haraj search API          -> data/raw/*.json                     (local only)
build_db.py     parse, clean, load        -> data/private/haraj_market_full.db   (local only)
                sql/00c_anonymise.sql     -> data/haraj_market.db                (published)
run_queries.py  sql/01-12                 -> results/
make_charts.py                            -> docs/
notebooks/price_model.ipynb               price prediction
dashboard.py                              Streamlit dashboard
```

- **Scraping** pulls each model and its Arabic/English spellings from Haraj's public
  search, at one request per second, with retries.
- **Cleaning** (`build_db.py`, `haraj_parser/`) extracts price, year, mileage and specs
  from Arabic text, and flags parts ads, loan takeovers, rentals, wanted posts, reposts,
  ads for a different car, and major or minor damage (including deployed airbags). It
  also handles prices quoted as the current bid, prices excluding VAT, warranty mileage
  ("ضمان 100 ألف كم") and prices that are really the mileage.
- **Outliers** (`sql/00b_flag_outliers.sql`) are prices far from the median of the same
  model in neighbouring years.

## Database

```
models          (model_id PK, search_term, name_en, make, body_type, origin)
cities          (city_id PK, name_ar, name_en, region)
sellers         (seller_id PK, username, is_business_name)
listings        (listing_id PK, model_id FK, city_id FK, seller_id FK, year, mileage_km,
                 price_sar, price_stated_sar, is_bid_price, vat_status, gearbox, fuel, trim,
                 specs_json, condition_tier, has_major_flaw, has_minor_flaw, is_parts,
                 is_financing, is_rental, is_wanted, is_sold, is_other_car, is_outlier,
                 title, url, post_date, first_seen, last_seen)
price_snapshots (listing_id FK, scraped_at, price_sar)

car_listings    view: whole-car ads for the searched model
clean_listings  view: car_listings with a usable asking price and year, no major damage,
                no outliers
```

## SQL

| File | Purpose |
|---|---|
| `00_schema.sql` | Tables, keys, constraints, indexes and views |
| `00b_flag_outliers.sql` | Flag prices far from the median of similar cars |
| `00c_anonymise.sql` | Build the public copy of the database |
| `01_market_overview.sql` | Listings and median price per model |
| `02_price_by_model_year.sql` | Price by model and model year |
| `03_depreciation.sql` | Yearly loss of value per model (log-linear fit, 95% CI) |
| `04_region_prices.sql` | Price differences between regions |
| `05_deal_ranking.sql` | Listings furthest below similar cars |
| `06_body_origin_retention.sql` | Japanese, Korean and American models within the same body type |
| `07_spec_premiums_json.sql` | Trim level and import spec vs price |
| `08_mileage_effect.sql` | Mileage vs price for the same model and year |
| `09_sellers.sql` | Businesses vs individual sellers |
| `10_data_quality.sql` | Raw-to-clean funnel |
| `11_price_changes.sql` | Asking-price changes between scrapes |
| `12_priced_vs_unpriced.sql` | Listings with and without an asking price |

`db.py` registers `LN`, `EXP` and `SQRT` for SQLite builds that lack them.

## Price model

[`notebooks/price_model.ipynb`](notebooks/price_model.ipynb) loads `clean_listings` with
SQL and predicts ln(asking price) from model, age, mileage, trim, spec, gearbox, region,
condition and seller type.

| Model | MAE (SAR) | MAPE | Median APE | R² (log) | R² (SAR) |
|---|---|---|---|---|---|
| Group mean (model + age) | 15,366 | 32.2% | 15.7% | 0.79 | 0.87 |
| Ridge, per-model age slopes | 12,252 | 19.9% | 14.4% | 0.90 | 0.93 |
| Gradient boosting | 10,537 | 17.7% | 11.7% | 0.93 | 0.94 |

5-fold cross-validation grouped by seller, so no seller appears in both training and
test data; hyperparameters are tuned with grouped inner cross-validation. The notebook
also covers back-transformation bias (Duan smearing), out-of-fold error analysis by
model and age, and permutation importance.

## Running

```bash
pip install -r requirements.txt
python run_queries.py                    # results/
python make_charts.py                    # docs/
python -m unittest discover -s tests
streamlit run dashboard.py               # or run_dashboard.bat
jupyter notebook notebooks/price_model.ipynb
```

The repository includes the anonymised database, so all of the above runs on a fresh
clone. Rebuilding from scratch needs a new scrape:

```bash
python scrape_raw.py        # data/raw/<date>_haraj_cars.json
python build_db.py          # full and public databases
python run_queries.py --private   # results with Haraj links, in results_private/
```

Each additional scrape adds price snapshots for query 11.

## Data and privacy

The listings are public, but they contain personal data (usernames, and phone numbers in
about 28% of the scraped ads), and the ad text belongs to Haraj and its users.

- Published: the anonymised database, aggregated results and charts. Usernames are
  replaced with `seller_<n>`, listing IDs with `L<nnnnn>`, and titles, ad text, links and
  post dates are removed.
- Not published: the raw scrape, the full database and `results_private/` (all in
  `.gitignore`).
- The tests check that the public database contains no usernames, titles, Haraj IDs or
  phone numbers, and that every query returns the same results on both databases.

Anonymised data falls outside the scope of Saudi Arabia's Personal Data Protection Law
(PDPL). Publishing only derived data follows Haraj's terms, which prohibit copying ads to
other sites. Data was collected at one request per second for a non-commercial project.

## Tests

`tests/test_sql_pipeline.py`:
- views exclude every flagged listing;
- the outlier rule keeps real new cars and flags junk prices in both directions;
- the funnel adds up to the total;
- the SQL median and regression match Python's `statistics` module;
- text rules for warranty mileage, VAT, rentals, instalments, bids and airbags;
- the public database is anonymised and returns the same results as the full one.

## Limitations

Asking prices, not sale prices. One snapshot of Haraj's search results, so a sample
rather than a census. Ads without a price are not random (query 12). Text parsing is
rule-based. See the end of [FINDINGS.md](FINDINGS.md).

## Notes

`haraj_parser/` is the Arabic listing parser from my earlier Haraj deal-finder project.
Only its car parsing is used here; the category profiles for GPUs and electronics come
from that project.
