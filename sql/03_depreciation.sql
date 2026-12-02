-- 03_depreciation.sql
-- Q: How fast does each model lose value with age?
-- Least-squares fit of ln(price) = a + b * age per model, from aggregates.
-- Yearly loss = 1 - exp(b); approximate 95% CI from the slope's standard error.
-- age = scrape year - model year, floored at 0 (next year's models count as new).
-- Models with 20+ cars from 2012 onward spanning 6+ model years.

WITH ref AS (
    SELECT CAST(strftime('%Y', MAX(last_seen), 'unixepoch') AS INTEGER) AS ref_year FROM listings
),
pts AS (
    SELECT m.name_en AS model,
           MAX(r.ref_year - c.year, 0) AS x,
           LN(c.price_sar)             AS y,
           c.year
    FROM clean_listings c
    JOIN models m ON m.model_id = c.model_id
    CROSS JOIN ref r
    WHERE c.year >= 2012
),
stats AS (
    SELECT model, COUNT(*) AS n, MIN(year) AS from_year, MAX(year) AS to_year,
           AVG(x) AS mx, AVG(y) AS my, AVG(x * x) AS mxx, AVG(x * y) AS mxy, AVG(y * y) AS myy
    FROM pts
    GROUP BY model
    HAVING COUNT(*) >= 20 AND MAX(year) - MIN(year) >= 6
),
fit AS (
    SELECT model, n, from_year, to_year,
           (mxy - mx * my) / (mxx - mx * mx)                 AS b,      -- slope
           my - ((mxy - mx * my) / (mxx - mx * mx)) * mx     AS a,      -- intercept
           n * (mxx - mx * mx)                               AS sxx,    -- spread of age
           n * (myy - my * my)                               AS sst     -- total variation of ln(price)
    FROM stats
),
resid AS (
    SELECT f.model, SUM((p.y - (f.a + f.b * p.x)) * (p.y - (f.a + f.b * p.x))) AS sse
    FROM fit f
    JOIN pts p ON p.model = f.model
    GROUP BY f.model
)
SELECT
    f.model,
    f.n                                                        AS listings_used,
    f.from_year || '-' || f.to_year                            AS model_years,
    ROUND(100 * (1 - EXP(f.b)), 1)                             AS pct_value_lost_per_year,
    ROUND(100 * (1 - EXP(f.b + 1.96 * SQRT(r.sse / (f.n - 2) / f.sxx))), 1) AS ci_low,
    ROUND(100 * (1 - EXP(f.b - 1.96 * SQRT(r.sse / (f.n - 2) / f.sxx))), 1) AS ci_high,
    ROUND(1 - r.sse / f.sst, 2)                                AS r_squared
FROM fit f
JOIN resid r ON r.model = f.model
ORDER BY pct_value_lost_per_year;
