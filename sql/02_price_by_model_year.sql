-- 02_price_by_model_year.sql
-- Q: What is the typical asking price for each model and model year?

SELECT
    m.name_en                                   AS model,
    c.year,
    COUNT(*)                                    AS listings,
    CAST(ROUND(AVG(c.price_sar)) AS INTEGER)    AS avg_price_sar,
    MIN(c.price_sar)                            AS min_price_sar,
    MAX(c.price_sar)                            AS max_price_sar,
    COUNT(c.mileage_km)                         AS with_mileage,     -- AVG below only uses these
    CAST(ROUND(AVG(c.mileage_km)) AS INTEGER)   AS avg_mileage_km
FROM clean_listings c
JOIN models m ON m.model_id = c.model_id
GROUP BY m.model_id, m.name_en, c.year
HAVING COUNT(*) >= 5                            -- at least 5 cars for a fair average
ORDER BY m.name_en, c.year DESC;
