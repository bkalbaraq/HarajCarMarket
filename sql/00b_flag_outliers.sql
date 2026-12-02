-- 00b_flag_outliers.sql
-- Flags asking prices that are likely parsing errors (a part's price, a down
-- payment, an instalment, a phone-number fragment). Run by build_db.py.
-- Each price is compared with the median of the same model in neighbouring years:
--   narrow: year ±1, at least 4 cars  -> flag below 0.40x or above 2.0x
--   wide:   year ±3, at least 3 cars  -> flag below 0.30x or above 2.5x
--           (used only when the narrow group is too small)
--   fewer cars: not flagged
-- Neighbouring years rather than the model's overall median, so new cars of a
-- model with mostly old listings are not flagged.

UPDATE listings SET is_outlier = 0;        -- safe to re-run

WITH base AS (                             -- the cars that could reach clean_listings
    SELECT listing_id, model_id, year, price_sar
    FROM car_listings
    WHERE is_financing = 0 AND is_sold = 0 AND has_major_flaw = 0 AND is_bid_price = 0
      AND price_sar BETWEEN 5000 AND 1500000
      AND year BETWEEN 1990 AND 2027
),
windows(win) AS (VALUES (1), (3)),
pairs AS (                                 -- each car paired with its neighbours (itself included)
    SELECT a.listing_id, a.price_sar AS own_price, w.win, b.price_sar AS other_price
    FROM base a
    CROSS JOIN windows w
    JOIN base b
      ON b.model_id = a.model_id
     AND ABS(b.year - a.year) <= w.win
),
ranked AS (
    SELECT listing_id, own_price, win, other_price,
           ROW_NUMBER() OVER (PARTITION BY listing_id, win ORDER BY other_price) AS rn,
           COUNT(*)     OVER (PARTITION BY listing_id, win)                      AS n
    FROM pairs
),
medians AS (
    SELECT listing_id, win, MAX(own_price) AS own_price, AVG(other_price) AS median_price, MAX(n) AS n
    FROM ranked
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2)  -- middle row (odd n) or the two middle rows (even n)
    GROUP BY listing_id, win
),
decision AS (
    SELECT nar.listing_id,
           nar.own_price,
           CASE WHEN nar.n >= 4 THEN 'narrow' WHEN wid.n >= 3 THEN 'wide' END            AS basis,
           CASE WHEN nar.n >= 4 THEN nar.median_price ELSE wid.median_price END          AS ref_price
    FROM medians nar
    JOIN medians wid ON wid.listing_id = nar.listing_id AND wid.win = 3
    WHERE nar.win = 1
)
UPDATE listings
SET is_outlier = 1
WHERE listing_id IN (
    SELECT listing_id
    FROM decision
    WHERE (basis = 'narrow' AND (own_price < 0.40 * ref_price OR own_price > 2.0 * ref_price))
       OR (basis = 'wide'   AND (own_price < 0.30 * ref_price OR own_price > 2.5 * ref_price))
);
