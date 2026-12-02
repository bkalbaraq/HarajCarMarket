# Findings

Snapshot of 2 December 2026: 2,593 public listings returned by Haraj's car-section search
(حراج السيارات) for Camry, Accord, Accent, Elantra, Sonata, Land Cruiser, Pajero, Yukon,
Tahoe and Hilux. 1,654 are whole-car ads for the searched model, and 583 have a usable
asking price and pass every quality rule (`clean_listings`).

Numbers come from the queries in `sql/` (full tables in `results/`) and from
`notebooks/price_model.ipynb`. Prices are asking prices including 15% VAT (one ad quoted
excluding VAT and was adjusted), not sale prices. Confidence intervals are approximate
95% intervals (normal approximation); with groups of 20–50 cars they are a rough guide.

![Data funnel](docs/data_funnel.png)

## 1. Data quality (query 10)

Each listing is counted once, at the first rule it fails.

| Step | Listings |
|---|---|
| Different car than the one searched | 283 |
| Parts and accessories | 647 |
| Wanted-to-buy, rentals, loan takeovers or instalments only, already sold | 93 |
| No asking price (sold by bidding, "على السوم") | 865 |
| Only number in the ad is the current bid ("السوم واصل 78 الف") | 94 |
| Price or year out of range, major damage, price outliers | 28 |
| Clean | 583 (22.5%) |

A quarter of the car-section results are parts ads, and 61% of whole-car ads have no
asking price (959 of 1,570). Reading the 94 current bids as asking prices would have
pulled averages down.

## 2. Ads without an asking price (query 12)

| | Ads | Avg model year | 2024 or newer | Avg mileage | Business seller |
|---|---|---|---|---|---|
| Asking price | 611 | 2018 | 29.2% | 243k km | 25.4% |
| No asking price | 959 | 2016 | 15.7% | 281k km | 12.0% |

New showroom stock usually shows a price, while older cars from individuals are usually
sold by bidding. Priced ads therefore skew newer, so all price comparisons below are made
within the same model and year.

## 3. Depreciation (queries 3 and 6)

`ln(price) = a + b × age` fitted per model in SQL, cars from 2012 onward. Yearly loss is
`1 − e^b`.

![Depreciation](docs/depreciation.png)

| Model | Value lost per year | 95% CI | R² | Cars |
|---|---|---|---|---|
| Land Cruiser | 6.2% | 4.8–7.7% | 0.69 | 32 |
| Accord | 9.4% | 7.1–11.7% | 0.72 | 25 |
| Accent | 10.6% | 9.8–11.4% | 0.88 | 85 |
| Elantra | 11.0% | 10.2–11.8% | 0.87 | 97 |
| Pajero | 11.1% | 8.3–13.8% | 0.52 | 54 |
| Sonata | 12.3% | 11.2–13.4% | 0.89 | 51 |
| Yukon | 12.9% | 12.0–13.9% | 0.91 | 60 |
| Tahoe | 13.7% | 11.8–15.5% | 0.81 | 44 |

- Land Cruiser's interval does not overlap with Pajero or any Korean or American model.
  It does overlap with Accord.
- Pajero has the weakest fit (R² 0.52). The model was discontinued; its newest listings
  are 2022 cars.
- Camry and Hilux have fewer than 20 clean cars from 2012 onward and are not fitted.

Within-model regression pooled by body type and origin (query 6):

| Body type | Origin (models) | Value lost per year | 95% CI |
|---|---|---|---|
| SUV | Japanese (Land Cruiser, Pajero) | 7.6% | 6.1–9.0% |
| SUV | American (Tahoe, Yukon) | 13.3% | 12.3–14.3% |
| Sedan | Japanese (Accord, Camry) | 9.3% | 7.9–10.7% |
| Sedan | Korean (Accent, Elantra, Sonata) | 11.1% | 10.6–11.6% |

The SUV difference is clear. The sedan intervals overlap. With two or three models per
group, these results describe these models rather than each country's cars in general.

## 4. Mileage, trim and spec (queries 7 and 8)

![Price factors](docs/price_factors.png)

Compared with the same model and year:

- Under 100k km: +8.1% (CI 2.1 to 14.0). Over 300k km: −7.4% (CI −13.5 to −1.4). The
  middle bands are not distinguishable from zero. 189 cars have a stated mileage and
  enough comparable cars.
- "Full option" (فل كامل): +15.0% (CI 8.4 to 21.6, 58 cars). "Standard" (ستاندر): −6.1%
  (CI −10.8 to −1.4, 29 cars). "Mid" is not distinguishable from zero. Trim is
  self-reported and missing from most ads.
- Saudi, GCC and imported specs: no detectable difference; all intervals include zero.

## 5. Regions (query 4)

Each car compared with the same model and year in the other regions:

| Region | Cars | vs other regions | 95% CI |
|---|---|---|---|
| Central | 111 | −1.9% | −6.0 to 2.1 |
| Eastern | 50 | −0.3% | −6.4 to 5.7 |
| Western | 72 | +2.2% | −2.1 to 6.5 |
| Southern | 22 | +9.2% | −2.1 to 20.4 |

All intervals include zero. The Southern estimate rests on 22 cars.

## 6. Sellers (query 9)

Business sellers are accounts with a showroom or company word in the username (معرض,
للسيارات, شركة, مؤسسة…) or 3+ car ads in the sample: 236 sellers with 20% of whole-car
ads. They omit the asking price in 39% of ads, against 65% for individuals, and mostly
list recent cars (average model year 2024 vs 2015). A dealer with few ads for these
models and a plain username is counted as an individual.

## 7. Listings below similar cars (query 5)

Clean listings ranked by how far they sit below other cars of the same model and year,
limited to ads with a stated mileage no higher than comparable cars and no damage
mentioned. The top 15 are 17–42% below. These are leads rather than confirmed bargains:
the first one is a UAE-registered car that requires an Emirati or resident ID to buy.

## 8. Price model (notebook)

ln(asking price) predicted from model, age, mileage, trim, spec, gearbox, region,
condition and seller type, with 5-fold cross-validation grouped by seller and
hyperparameters tuned by grouped inner cross-validation.

| Model | MAE (SAR) | MAPE | Median APE | R² (log) | R² (SAR) |
|---|---|---|---|---|---|
| Group mean (model + age) | 15,366 | 32.2% | 15.7% | 0.79 | 0.87 |
| Ridge, per-model age slopes | 12,252 | 19.9% | 14.4% | 0.90 | 0.93 |
| Gradient boosting | 10,537 | 17.7% | 11.7% | 0.93 | 0.94 |

- Permutation importance: age and model dominate, followed by mileage. Trim, region,
  gearbox, seller type, condition and spec add very little, which matches queries 4, 7
  and 8. Age and mileage are correlated, so their individual importances are approximate.
- Errors grow with age: about 9% for cars up to two years old and 29% for cars older
  than 15, where condition varies most and prices are low.
- The largest errors are cheap old cars and listings with likely data problems (for
  example a 2011 Pajero listed with 26,000 km). Hilux, Accord, Tahoe and Camry are the
  hardest models; Hilux (15 listings) and Land Cruiser are underpredicted by a median of
  18% and 8%.
- Converting log predictions back with exp() leaves predicted totals 2–3% low. Duan's
  smearing factor removes most of this bias for Ridge and about a third for gradient
  boosting, at a small cost in percentage error.
- Random folds and seller-grouped folds give almost the same scores, because 538 sellers
  posted the 583 clean listings.
- `clean_listings` excludes outliers identified using prices from the whole dataset, so
  the cross-validated errors are slightly optimistic for unusual prices.

## Limitations

- Asking prices, not sale prices.
- Ads without an asking price are not a random subset (section 2).
- One snapshot of Haraj's search results: a sample, not a census. Riyadh (40%) and
  Qassim (14%) account for over half of whole-car ads.
- Price, mileage, trim and damage come from rule-based parsing of Arabic text; some errors
  remain (for example a "2025" Accent listed by Haraj as 2026). The outlier step catches
  the obvious ones.
- Price-change tracking (query 11) needs at least two scrapes.
