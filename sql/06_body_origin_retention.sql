-- 06_body_origin_retention.sql
-- Q: Within the same body type, do Japanese, Korean or American models hold
--    their value better?
-- Within-model (fixed effects) regression of ln(price) on age: age and ln(price)
-- are centred on each model's mean, then pooled per body type and origin.
-- Residual degrees of freedom: n - k - 1 (k = number of models).

WITH ref AS (
    SELECT CAST(strftime('%Y', MAX(last_seen), 'unixepoch') AS INTEGER) AS ref_year FROM listings
),
pts AS (
    SELECT m.body_type, m.origin, m.name_en,
           MAX(r.ref_year - c.year, 0) AS x,
           LN(c.price_sar)             AS y
    FROM clean_listings c
    JOIN models m ON m.model_id = c.model_id
    CROSS JOIN ref r
    WHERE c.year >= 2012
),
centred AS (
    SELECT body_type, origin, name_en,
           x - AVG(x) OVER (PARTITION BY name_en) AS dx,
           y - AVG(y) OVER (PARTITION BY name_en) AS dy
    FROM pts
),
model_lists AS (
    SELECT body_type, origin, GROUP_CONCAT(name_en, ', ') AS models
    FROM (SELECT DISTINCT body_type, origin, name_en FROM pts ORDER BY name_en)
    GROUP BY body_type, origin
),
fit AS (
    SELECT body_type, origin,
           COUNT(*)                        AS n,
           COUNT(DISTINCT name_en)         AS k,
           SUM(dx * dy) / SUM(dx * dx)     AS b,
           SUM(dx * dx)                    AS sxx
    FROM centred
    GROUP BY body_type, origin
    HAVING COUNT(*) >= 30
),
resid AS (
    SELECT f.body_type, f.origin, SUM((c.dy - f.b * c.dx) * (c.dy - f.b * c.dx)) AS sse
    FROM fit f
    JOIN centred c ON c.body_type = f.body_type AND c.origin = f.origin
    GROUP BY f.body_type, f.origin
)
SELECT
    f.body_type,
    f.origin,
    ml.models,
    f.n                                                                        AS listings_used,
    ROUND(100 * (1 - EXP(f.b)), 1)                                             AS pct_value_lost_per_year,
    ROUND(100 * (1 - EXP(f.b + 1.96 * SQRT(r.sse / (f.n - f.k - 1) / f.sxx))), 1)   AS ci_low,
    ROUND(100 * (1 - EXP(f.b - 1.96 * SQRT(r.sse / (f.n - f.k - 1) / f.sxx))), 1)   AS ci_high
FROM fit f
JOIN resid r        ON r.body_type  = f.body_type AND r.origin  = f.origin
JOIN model_lists ml ON ml.body_type = f.body_type AND ml.origin = f.origin
ORDER BY f.body_type, pct_value_lost_per_year;
