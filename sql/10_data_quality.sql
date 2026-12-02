-- 10_data_quality.sql
-- Q: How much of the scrape is usable for price analysis, and why is the rest dropped?
-- Each listing is counted once, at the first rule it fails (same order as the
-- car_listings and clean_listings views), so the steps add up to the total.

WITH reasons AS (
    SELECT CASE
        WHEN model_id IS NULL OR is_other_car = 1         THEN '01 Different car than searched'
        WHEN is_parts = 1                                 THEN '02 Parts / accessories ad'
        WHEN is_wanted = 1                                THEN '03 Wanted-to-buy post'
        WHEN is_rental = 1                                THEN '04 Car for rent'
        WHEN is_financing = 1                             THEN '05 Loan takeover / instalments only'
        WHEN is_sold = 1                                  THEN '06 Already sold'
        WHEN price_sar IS NULL                            THEN '07 No asking price (bidding)'
        WHEN is_bid_price = 1                             THEN '08 Price quoted is the current bid (السوم)'
        WHEN price_sar NOT BETWEEN 5000 AND 1500000       THEN '09 Price outside 5k-1.5M SAR'
        WHEN year IS NULL                                 THEN '10 Model year not found'
        WHEN year NOT BETWEEN 1990 AND 2027               THEN '11 Model year outside 1990-2027'
        WHEN has_major_flaw = 1                           THEN '12 Major damage (salvage, burned, airbags...)'
        WHEN is_outlier = 1                               THEN '13 Price outlier vs similar cars'
        ELSE                                                   '14 Clean, analysis-ready'
    END AS step
    FROM listings
)
SELECT
    step,
    COUNT(*)                                                         AS listings,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)               AS pct_of_total,
    SUM(COUNT(*)) OVER (ORDER BY step DESC)                          AS listings_reaching_step
FROM reasons
GROUP BY step
ORDER BY step;
