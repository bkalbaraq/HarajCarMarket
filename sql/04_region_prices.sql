-- 04_region_prices.sql
-- Q: Are cars priced higher or lower in some regions?
-- Each car is compared with the average of the same model and year in the other
-- regions. Approximate 95% CI: mean ± 1.96 * sqrt((avg(x²) - avg(x)²) / (n - 1)).

WITH ksa AS (
    SELECT c.model_id, c.year, c.price_sar, ci.region
    FROM clean_listings c
    JOIN cities ci ON ci.city_id = c.city_id
    WHERE ci.region NOT IN ('Outside KSA', 'Unknown')
),
sums AS (
    SELECT region, price_sar,
           SUM(price_sar) OVER (PARTITION BY model_id, year)          AS sum_all,
           COUNT(*)       OVER (PARTITION BY model_id, year)          AS n_all,
           SUM(price_sar) OVER (PARTITION BY model_id, year, region)  AS sum_region,
           COUNT(*)       OVER (PARTITION BY model_id, year, region)  AS n_region
    FROM ksa
),
diffs AS (
    SELECT region,
           100.0 * (price_sar - (sum_all - sum_region) * 1.0 / (n_all - n_region))
                 / ((sum_all - sum_region) * 1.0 / (n_all - n_region))   AS pct_diff
    FROM sums
    WHERE n_all - n_region >= 3          -- at least 3 same model-year cars elsewhere
)
SELECT
    region,
    COUNT(*)                                                   AS listings,
    ROUND(AVG(pct_diff), 1) + 0.0                              AS pct_vs_other_regions,
    ROUND(AVG(pct_diff) - 1.96 * SQRT(MAX(AVG(pct_diff * pct_diff) - AVG(pct_diff) * AVG(pct_diff), 0)
                                      / (COUNT(*) - 1)), 1) + 0.0 AS ci_low,
    ROUND(AVG(pct_diff) + 1.96 * SQRT(MAX(AVG(pct_diff * pct_diff) - AVG(pct_diff) * AVG(pct_diff), 0)
                                      / (COUNT(*) - 1)), 1) + 0.0 AS ci_high
FROM diffs
GROUP BY region
HAVING COUNT(*) >= 20
ORDER BY pct_vs_other_regions;
