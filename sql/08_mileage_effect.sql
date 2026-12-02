-- 08_mileage_effect.sql
-- Q: For the same model and year, how does mileage relate to the asking price?
-- Baseline: all clean cars of the same model and year (excluding the car itself),
-- whether or not they state a mileage.

WITH comps AS (
    SELECT c.mileage_km, c.price_sar,
           (SUM(c.price_sar) OVER w - c.price_sar) * 1.0 / NULLIF(COUNT(*) OVER w - 1, 0) AS avg_others,
           COUNT(*) OVER w - 1                                                           AS others
    FROM clean_listings c
    WINDOW w AS (PARTITION BY c.model_id, c.year)
),
banded AS (
    SELECT
        CASE
            WHEN mileage_km <  100000 THEN '1) under 100k km'
            WHEN mileage_km <  200000 THEN '2) 100k-200k km'
            WHEN mileage_km <  300000 THEN '3) 200k-300k km'
            ELSE                           '4) 300k+ km'
        END AS mileage_band,
        100.0 * (price_sar - avg_others) / avg_others AS pct_diff
    FROM comps
    WHERE mileage_km IS NOT NULL AND others >= 4
)
SELECT
    mileage_band,
    COUNT(*)                                                    AS listings,
    ROUND(AVG(pct_diff), 1) + 0.0                                     AS pct_vs_same_model_year,
    ROUND(AVG(pct_diff) - 1.96 * SQRT(MAX(AVG(pct_diff * pct_diff) - AVG(pct_diff) * AVG(pct_diff), 0)
                                      / (COUNT(*) - 1)), 1)     AS ci_low,
    ROUND(AVG(pct_diff) + 1.96 * SQRT(MAX(AVG(pct_diff * pct_diff) - AVG(pct_diff) * AVG(pct_diff), 0)
                                      / (COUNT(*) - 1)), 1)     AS ci_high
FROM banded
GROUP BY mileage_band
ORDER BY mileage_band;
