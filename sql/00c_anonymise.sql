-- 00c_anonymise.sql
-- Builds the public database from a copy of the full one (run by build_db.py):
--   seller usernames          -> seller_<n>
--   Haraj listing ids         -> L00001, L00002, ...
--   titles, links, post dates -> NULL
-- None of these columns are used by the analysis queries, so results are
-- identical on both databases (checked in tests/test_sql_pipeline.py).

PRAGMA foreign_keys = OFF;

UPDATE sellers SET username = 'seller_' || seller_id;

CREATE TEMP TABLE id_map AS
SELECT listing_id AS old_id,
       printf('L%05d', ROW_NUMBER() OVER (ORDER BY first_seen, model_id, year, price_sar, listing_id)) AS new_id
FROM listings;

UPDATE price_snapshots
SET listing_id = (SELECT new_id FROM id_map WHERE old_id = price_snapshots.listing_id);

UPDATE listings
SET listing_id = (SELECT new_id FROM id_map WHERE old_id = listings.listing_id),
    title      = NULL,
    url        = NULL,
    post_date  = NULL;

DROP TABLE id_map;
PRAGMA foreign_keys = ON;
