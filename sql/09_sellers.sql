-- 09_sellers.sql
-- Q: How do businesses (showrooms, companies) differ from individual sellers?
-- Business: username contains a showroom/company word (معرض, للسيارات, شركة,
-- مؤسسة, كارز, motors...) or 3+ car ads in the sample. Whole-car ads only.
-- A dealer with few ads for these 10 models and a plain username is counted
-- as an individual.

WITH seller_ads AS (
    SELECT s.seller_id, s.is_business_name, COUNT(*) AS car_ads
    FROM car_listings c
    JOIN sellers s ON s.seller_id = c.seller_id
    GROUP BY s.seller_id, s.is_business_name
),
segmented AS (
    SELECT seller_id,
           CASE WHEN is_business_name = 1 OR car_ads >= 3 THEN 'Business (showroom / company / 3+ ads)'
                ELSE 'Individual' END AS segment
    FROM seller_ads
)
SELECT
    sg.segment,
    COUNT(DISTINCT sg.seller_id)                                                   AS sellers,
    COUNT(*)                                                                       AS car_ads,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM car_listings WHERE seller_id IS NOT NULL), 1)
                                                                                   AS pct_of_car_ads,
    ROUND(100.0 * AVG(c.price_sar IS NULL OR c.is_bid_price = 1), 1)              AS pct_without_asking_price,
    ROUND(100.0 * AVG(c.condition_tier = 'new'), 1)                                AS pct_brand_new,
    CAST(ROUND(AVG(c.year)) AS INTEGER)                                            AS avg_model_year
FROM segmented sg
JOIN car_listings c ON c.seller_id = sg.seller_id
GROUP BY sg.segment
ORDER BY car_ads DESC;
