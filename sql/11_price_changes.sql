-- 11_price_changes.sql
-- Q: Which asking prices changed between scrapes?
-- Needs two or more scrape runs. Whole-car ads only.

WITH ordered AS (
    SELECT listing_id, scraped_at, price_sar,
           ROW_NUMBER() OVER (PARTITION BY listing_id ORDER BY scraped_at ASC)  AS first_rn,
           ROW_NUMBER() OVER (PARTITION BY listing_id ORDER BY scraped_at DESC) AS last_rn
    FROM price_snapshots
),
changes AS (
    SELECT f.listing_id,
           f.price_sar                        AS first_price,
           l.price_sar                        AS latest_price,
           date(f.scraped_at, 'unixepoch')    AS first_seen,
           date(l.scraped_at, 'unixepoch')    AS latest_seen
    FROM ordered f
    JOIN ordered l ON l.listing_id = f.listing_id AND l.last_rn = 1
    WHERE f.first_rn = 1
      AND f.scraped_at <> l.scraped_at
      AND f.price_sar <> l.price_sar
)
SELECT
    m.name_en                                                                    AS model,
    c.year,
    ch.first_price,
    ch.latest_price,
    ch.latest_price - ch.first_price                                             AS change_sar,
    ROUND(100.0 * (ch.latest_price - ch.first_price) / NULLIF(ch.first_price, 0), 1) AS change_pct,
    ch.first_seen,
    ch.latest_seen,
    c.url
FROM changes ch
JOIN car_listings c ON c.listing_id = ch.listing_id
JOIN models m ON m.model_id = c.model_id
ORDER BY change_pct;
