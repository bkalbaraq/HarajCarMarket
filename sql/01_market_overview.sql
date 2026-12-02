-- 01_market_overview.sql
-- Q: How many clean listings does each model have, and what does a typical car cost?
-- Median: with integer division, rows (n+1)/2 and (n+2)/2 are the middle row
-- (odd n) or the two middle rows (even n); their average is the median.

WITH ranked AS (
    SELECT model_id, price_sar,
           ROW_NUMBER() OVER (PARTITION BY model_id ORDER BY price_sar) AS rn,
           COUNT(*)     OVER (PARTITION BY model_id)                    AS n
    FROM clean_listings
),
medians AS (
    SELECT model_id, AVG(price_sar) AS median_price
    FROM ranked
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
    GROUP BY model_id
)
SELECT
    m.name_en                                    AS model,
    m.make,
    m.body_type,
    COUNT(*)                                     AS clean_listings,
    CAST(ROUND(md.median_price) AS INTEGER)      AS median_price_sar,
    CAST(ROUND(AVG(c.price_sar)) AS INTEGER)     AS avg_price_sar,
    MIN(c.year)                                  AS oldest_year,
    MAX(c.year)                                  AS newest_year,
    COUNT(c.mileage_km)                          AS with_mileage,
    CAST(ROUND(AVG(c.mileage_km)) AS INTEGER)    AS avg_mileage_km
FROM clean_listings c
JOIN models  m  ON m.model_id  = c.model_id
JOIN medians md ON md.model_id = c.model_id
GROUP BY m.model_id, m.name_en, m.make, m.body_type, md.median_price
ORDER BY clean_listings DESC;
