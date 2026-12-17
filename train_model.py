import os
import joblib
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

# 1. PostgreSQL'e bağlan ve veriyi SQL ile çek (DB -> ML)
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
engine = create_engine(f"postgresql+psycopg2://postgres:1234@{DB_HOST}:5432/steam_rec")
df = pd.read_sql("""
    SELECT r.user_id, r.app_id, r.hours, r.is_recommended,
           g.positive_ratio, g.user_reviews, g.price_final
    FROM reviews r
    JOIN game g ON g.app_id = r.app_id
""", engine)

# 2. Ön işleme: Girdi (X) ve Hedef (y) ayır, %80 eğitim / %20 test böl
X = df[["hours", "positive_ratio", "user_reviews", "price_final"]].fillna(0)
y = df["is_recommended"].astype(int)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# 3. Modeli eğit ve test et
model = RandomForestClassifier(n_estimators=50, max_depth=8, random_state=42)
model.fit(X_train, y_train)
joblib.dump(model, "model.joblib")
y_pred = model.predict(X_test)

print("Accuracy :", round(accuracy_score(y_test, y_pred), 4))
print("Precision:", round(precision_score(y_test, y_pred), 4))
print("Recall   :", round(recall_score(y_test, y_pred), 4))
print("F1-Score :", round(f1_score(y_test, y_pred), 4))

# 4. Modelin beğeni tahmini skorlarını hesapla ve DB'ye geri yaz (ML -> DB)
df["predicted_store"] = model.predict_proba(X)[:, 1].round(4)

# İlk 500 satırı örnek öneri olarak recommendations tablosuna kaydet
recs = df[["user_id", "app_id", "predicted_store"]].head(500).copy()
recs["rank_position"] = 1
recs["model_name"] = "RandomForest"

with engine.begin() as conn:
    conn.execute(text("TRUNCATE TABLE recommendations RESTART IDENTITY;"))
recs.to_sql("recommendations", engine, if_exists="append", index=False)
print("500 tahmin PostgreSQL 'recommendations' tablosuna kaydedildi!")