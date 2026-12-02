-- 12_priced_vs_unpriced.sql
-- Q: Are ads without an asking price different cars from priced ones?
-- An ad whose only number is the current bid (السوم) counts as unpriced.

SELECT
    CASE WHEN c.price_sar IS NULL OR c.is_bid_price = 1 THEN 'No asking price (bidding)'
         ELSE 'Has asking price' END                             AS group_name,
    COUNT(*)                                                     AS car_ads,
    CAST(ROUND(AVG(c.year)) AS INTEGER)                          AS avg_model_year,
    ROUND(100.0 * AVG(c.year >= 2024), 1)                        AS pct_2024_or_newer,
    ROUND(100.0 * AVG(c.mileage_km IS NOT NULL), 1)              AS pct_mileage_stated,
    CAST(ROUND(AVG(c.mileage_km)) AS INTEGER)                    AS avg_mileage_km,
    ROUND(100.0 * AVG(c.has_major_flaw), 1)                      AS pct_major_damage,
    ROUND(100.0 * AVG(c.has_minor_flaw), 1)                      AS pct_minor_flaw,
    ROUND(100.0 * AVG(s.is_business_name), 1)                    AS pct_business_name
FROM car_listings c
LEFT JOIN sellers s ON s.seller_id = c.seller_id
WHERE c.is_financing = 0 AND c.is_sold = 0
GROUP BY group_name
ORDER BY group_name;
