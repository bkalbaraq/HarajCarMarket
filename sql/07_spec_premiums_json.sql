-- 07_spec_premiums_json.sql
-- Q: How do trim level and import spec relate to the asking price of similar cars?
-- Specs come from the JSON column. Trim values can be prefixed by a trim code
-- ("GLS · Full option (فل كامل)"), hence LIKE '%...%'.
-- Baseline: same model and year, excluding the car itself.
-- Trim is self-reported and missing in most ads.

WITH base AS (
    SELECT
        c.price_sar,
        json_extract(c.specs_json, '$.trim')   AS trim,
        json_extract(c.specs_json, '$.origin') AS spec_origin,
        (SUM(c.price_sar) OVER w - c.price_sar) * 1.0 / NULLIF(COUNT(*) OVER w - 1, 0) AS avg_others,
        COUNT(*) OVER w - 1                                                           AS others
    FROM clean_listings c
    WINDOW w AS (PARTITION BY c.model_id, c.year)
),
labelled AS (
    SELECT 'Trim' AS attribute,
           CASE WHEN trim LIKE '%Full option%' THEN 'Full option (فل كامل)'
                WHEN trim LIKE '%Mid%'         THEN 'Mid (نص فل)'
                WHEN trim LIKE '%Standard%'    THEN 'Standard (ستاندر)' END AS value,
           price_sar, avg_others, others
    FROM base
    UNION ALL
    SELECT 'Spec origin',
           CASE WHEN spec_origin LIKE '%Saudi%'    THEN 'Saudi spec (سعودي)'
                WHEN spec_origin LIKE '%GCC%'      THEN 'GCC spec (خليجي)'
                WHEN spec_origin LIKE '%Imported%' THEN 'Imported (وارد)' END,
           price_sar, avg_others, others
    FROM base
),
diffs AS (
    SELECT attribute, value, 100.0 * (price_sar - avg_others) / avg_others AS pct_diff
    FROM labelled
    WHERE value IS NOT NULL AND others >= 3
)
SELECT
    attribute,
    value,
    COUNT(*)                                                    AS listings,
    ROUND(AVG(pct_diff), 1) + 0.0                                     AS pct_vs_similar_cars,
    ROUND(AVG(pct_diff) - 1.96 * SQRT(MAX(AVG(pct_diff * pct_diff) - AVG(pct_diff) * AVG(pct_diff), 0)
                                      / (COUNT(*) - 1)), 1)     AS ci_low,
    ROUND(AVG(pct_diff) + 1.96 * SQRT(MAX(AVG(pct_diff * pct_diff) - AVG(pct_diff) * AVG(pct_diff), 0)
                                      / (COUNT(*) - 1)), 1)     AS ci_high
FROM diffs
GROUP BY attribute, value
HAVING COUNT(*) >= 10
ORDER BY attribute DESC, pct_vs_similar_cars DESC;
