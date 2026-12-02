-- 05_deal_ranking.sql
-- Q: Which clean listings are priced furthest below similar cars?
-- Similar = same model and year, excluding the car itself, at least 4 others.
-- Only cars with a stated mileage no higher than 1.25x the others' average
-- (at least 2 others with a stated mileage) and no damage mentioned in the ad.
-- Results are leads to check, not confirmed bargains.

WITH comps AS (
    SELECT c.listing_id, m.name_en AS model, c.year, c.mileage_km, c.price_sar,
           c.has_minor_flaw, ci.name_en AS city, c.url,
           (SUM(c.price_sar) OVER w - c.price_sar) * 1.0 / NULLIF(COUNT(*) OVER w - 1, 0) AS avg_others,
           COUNT(*) OVER w - 1                                                   AS others,
           (SUM(c.mileage_km) OVER w - COALESCE(c.mileage_km, 0)) * 1.0
               / NULLIF(COUNT(c.mileage_km) OVER w - (c.mileage_km IS NOT NULL), 0) AS avg_others_km,
           COUNT(c.mileage_km) OVER w - (c.mileage_km IS NOT NULL)               AS others_with_km
    FROM clean_listings c
    JOIN models m ON m.model_id = c.model_id
    LEFT JOIN cities ci ON ci.city_id = c.city_id
    WINDOW w AS (PARTITION BY c.model_id, c.year)
),
scored AS (
    SELECT *, 100.0 * (avg_others - price_sar) / avg_others AS pct_below
    FROM comps
    WHERE others >= 4
      AND mileage_km IS NOT NULL
      AND has_minor_flaw = 0
      AND others_with_km >= 2
      AND mileage_km <= 1.25 * avg_others_km
)
SELECT
    RANK() OVER (ORDER BY pct_below DESC, price_sar, model, year, mileage_km) AS deal_rank,
    model, year, mileage_km, price_sar,
    CAST(ROUND(avg_others) AS INTEGER)                  AS avg_similar_cars,
    ROUND(pct_below, 1)                                 AS pct_below_similar,
    city,
    url
FROM scored
WHERE pct_below BETWEEN 10 AND 50     -- more than 50% below is usually a typo or a down payment
ORDER BY deal_rank, listing_id
LIMIT 15;
