-- RecoMart feature warehouse schema (SQLite)

CREATE TABLE IF NOT EXISTS user_features (
    user_id INTEGER PRIMARY KEY,
    rating_count INTEGER NOT NULL,          -- user activity frequency
    avg_rating REAL NOT NULL,               -- average rating given by the user
    rating_stddev REAL,                     -- spread of the user's ratings
    first_rating_ts INTEGER,
    last_rating_ts INTEGER,
    computed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS item_features (
    item_id INTEGER PRIMARY KEY,
    rating_count INTEGER NOT NULL,          -- item popularity
    avg_rating REAL NOT NULL,               -- average rating received by the item
    rating_stddev REAL,
    popularity_rank INTEGER,                -- 1 = most rated
    computed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS item_cooccurrence (
    item_id_a INTEGER NOT NULL,
    item_id_b INTEGER NOT NULL,
    cooccurrence_count INTEGER NOT NULL,    -- number of users who rated both items
    jaccard_similarity REAL NOT NULL,       -- co-occurrence / union of raters
    computed_at TEXT NOT NULL,
    PRIMARY KEY (item_id_a, item_id_b)
);
