-- 00_schema.sql
-- SQLite schema: listings (fact), models / cities / sellers (dimensions),
-- price_snapshots (one row per listing per scrape), and two views.

CREATE TABLE models (
    model_id     INTEGER PRIMARY KEY,
    search_term  TEXT NOT NULL UNIQUE,      -- Arabic name used on Haraj, e.g. 'كامري'
    name_en      TEXT NOT NULL UNIQUE,      -- e.g. 'Camry'
    make         TEXT NOT NULL,             -- e.g. 'Toyota'
    body_type    TEXT NOT NULL CHECK (body_type IN ('Sedan', 'SUV', 'Pickup')),
    origin       TEXT NOT NULL              -- 'Japanese', 'Korean', 'American'
);

CREATE TABLE cities (
    city_id  INTEGER PRIMARY KEY,
    name_ar  TEXT NOT NULL UNIQUE,          -- as written on Haraj, e.g. 'الرياض'
    name_en  TEXT NOT NULL,
    region   TEXT NOT NULL                  -- Central / Western / Eastern / Northern / Southern / Outside KSA
);

CREATE TABLE sellers (
    seller_id         INTEGER PRIMARY KEY,
    username          TEXT NOT NULL UNIQUE,
    is_business_name  INTEGER NOT NULL DEFAULT 0   -- username contains معرض / للسيارات / شركة / مؤسسة / كارز ...
);

CREATE TABLE listings (
    listing_id        TEXT PRIMARY KEY,     -- Haraj post id
    model_id          INTEGER REFERENCES models(model_id),   -- NULL = ad is for a different car
    city_id           INTEGER REFERENCES cities(city_id),
    seller_id         INTEGER REFERENCES sellers(seller_id),
    year              INTEGER,              -- model year
    mileage_km        INTEGER,
    price_sar         INTEGER CHECK (price_sar IS NULL OR price_sar > 0),
                                            -- asking price incl. 15% VAT (NULL = bidding / not stated)
    price_stated_sar  INTEGER,              -- the number exactly as written in the ad
    is_bid_price      INTEGER NOT NULL DEFAULT 0,  -- that number is the current bid (السوم), not an asking price
    vat_status        TEXT CHECK (vat_status IN ('incl', 'excl')),  -- only when the ad says so
    gearbox           TEXT,
    fuel              TEXT,
    trim              TEXT,
    specs_json        TEXT,                 -- all parsed specs as JSON (query with json_extract)
    condition_tier    TEXT,                 -- new / used / refurbished
    has_major_flaw    INTEGER NOT NULL DEFAULT 0,  -- salvage, burned, flooded, heavy crash, deployed airbags, engine/gearbox problem
    has_minor_flaw    INTEGER NOT NULL DEFAULT 0,  -- repaint, small accident, needs maintenance, scratches
    is_parts          INTEGER NOT NULL DEFAULT 0,  -- parts / accessories ad
    is_financing      INTEGER NOT NULL DEFAULT 0,  -- loan takeover (تقبيل) or instalments-only
    is_rental         INTEGER NOT NULL DEFAULT 0,  -- car for rent (للايجار)
    is_wanted         INTEGER NOT NULL DEFAULT 0,  -- "wanted to buy" post (مطلوب)
    is_sold           INTEGER NOT NULL DEFAULT 0,
    is_other_car      INTEGER NOT NULL DEFAULT 0,  -- matched the search but is another car
    is_outlier        INTEGER NOT NULL DEFAULT 0,  -- price far from similar cars (set by 00b_flag_outliers.sql)
    title             TEXT,
    url               TEXT,
    post_date         INTEGER,              -- unix time the ad was posted
    first_seen        INTEGER NOT NULL,     -- unix time of first scrape
    last_seen         INTEGER NOT NULL
);

CREATE TABLE price_snapshots (
    listing_id  TEXT NOT NULL REFERENCES listings(listing_id),
    scraped_at  INTEGER NOT NULL,
    price_sar   INTEGER NOT NULL CHECK (price_sar > 0),
    PRIMARY KEY (listing_id, scraped_at)
);

CREATE INDEX idx_listings_model_year ON listings(model_id, year);
CREATE INDEX idx_listings_city       ON listings(city_id);
CREATE INDEX idx_listings_seller     ON listings(seller_id);

-- Whole-car ads for the searched models (priced or not). Used for questions
-- about the market itself, e.g. sellers and missing prices.
CREATE VIEW car_listings AS
SELECT l.*
FROM listings l
WHERE l.model_id IS NOT NULL
  AND l.is_other_car = 0
  AND l.is_parts = 0
  AND l.is_wanted = 0
  AND l.is_rental = 0;

-- Analysis-ready listings for price questions. Every condition here appears,
-- in the same order, as a step in 10_data_quality.sql.
CREATE VIEW clean_listings AS
SELECT l.*
FROM car_listings l
WHERE l.is_financing = 0
  AND l.is_sold = 0
  AND l.price_sar IS NOT NULL
  AND l.is_bid_price = 0
  AND l.price_sar BETWEEN 5000 AND 1500000
  AND l.year BETWEEN 1990 AND 2027
  AND l.has_major_flaw = 0
  AND l.is_outlier = 0;
