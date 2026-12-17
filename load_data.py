import os
import json
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import JSONB

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
engine = create_engine(f"postgresql+psycopg2://postgres:1234@{DB_HOST}:5432/steam_rec")
with engine.begin() as conn:
    conn.execute(text("TRUNCATE TABLE recommendations, reviews, game_jsonb, users, game CASCADE;"))

# 1. Oyunları yükle
games = pd.read_csv("data/games.csv")[
    ["app_id", "title", "date_release", "rating", "positive_ratio", "user_reviews", "price_final"]
]
games.to_sql("game", engine, if_exists="append", index=False)
print("Oyunlar yüklendi:", len(games))

# 2. İlk 100.000 incelemeyi al
rev = pd.read_csv("data/recommendations.csv", nrows=100_000)[
    ["review_id", "app_id", "user_id", "is_recommended", "hours", "date"]
].rename(columns={"date": "review_date"})
rev = rev[rev["app_id"].isin(games["app_id"])]

# 3. Bu incelemeleri yazan kullanıcıları yükle
users = rev.groupby("user_id").size().reset_index(name="reviews_count")
users["products"] = users["reviews_count"]
users[["user_id", "products", "reviews_count"]].to_sql("users", engine, if_exists="append", index=False)
print("Kullanıcılar yüklendi:", len(users))

# 4. İncelemeleri yükle
rev.to_sql("reviews", engine, if_exists="append", index=False)
print("İncelemeler yüklendi:", len(rev))

# 5. JSONB metadata'yı yükle (tüm oyunlar)
valid_ids = set(games["app_id"])
meta_rows = []
with open("data/games_metadata.json", encoding="utf-8") as f:
    for line in f:
        obj = json.loads(line)
        if obj["app_id"] in valid_ids:
            meta_rows.append({"app_id": obj["app_id"], "metadata": obj})

pd.DataFrame(meta_rows).to_sql(
    "game_jsonb", engine, if_exists="append", index=False, dtype={"metadata": JSONB}
)
print("JSONB yüklendi:", len(meta_rows))