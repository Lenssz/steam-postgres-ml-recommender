-- Steam Oyun Öneri Sistemi: PostgreSQL 16 Şema ve İndeks Tanımları (3NF + JSONB)

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    products INTEGER,
    reviews_count INTEGER
);

CREATE TABLE IF NOT EXISTS game (
    app_id INTEGER PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    date_release DATE,
    rating VARCHAR(64),
    positive_ratio INTEGER,
    user_reviews INTEGER,
    price_final NUMERIC(10, 2)
);

CREATE TABLE IF NOT EXISTS reviews (
    review_id INTEGER PRIMARY KEY,
    app_id INTEGER NOT NULL REFERENCES game(app_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    is_recommended BOOLEAN NOT NULL,
    hours NUMERIC(10, 1),
    review_date DATE
);

CREATE TABLE IF NOT EXISTS recommendations (
    rec_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    app_id INTEGER NOT NULL REFERENCES game(app_id) ON DELETE CASCADE,
    predicted_store DOUBLE PRECISION NOT NULL,
    rank_position SMALLINT NOT NULL,
    model_name VARCHAR(64) NOT NULL
);

CREATE TABLE IF NOT EXISTS game_jsonb (
    app_id INTEGER PRIMARY KEY REFERENCES game(app_id) ON DELETE CASCADE,
    metadata JSONB NOT NULL
);

-- İkincil B-Tree ve GIN İndeksleri
CREATE INDEX IF NOT EXISTS idx_reviews_user ON reviews (user_id);
CREATE INDEX IF NOT EXISTS idx_reviews_app ON reviews (app_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_user ON recommendations (user_id);
CREATE INDEX IF NOT EXISTS idx_game_jsonb_tags_gin ON game_jsonb USING GIN ((metadata->'tags'));
