import os
import time
import numpy as np
import pandas as pd
import streamlit as st
from scipy.sparse import csr_matrix, hstack
from sqlalchemy import create_engine, text
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import MinMaxScaler

st.set_page_config(page_title="Steam Oyun Öneri Sistemi", layout="wide")
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
engine = create_engine(f"postgresql+psycopg2://postgres:1234@{DB_HOST}:5432/steam_rec")


@st.cache_resource
def build_knn_recommender():
    """PostgreSQL'den oyun özellikleri + JSONB etiketlerini (tags) çekip Hibrit kNN modeli kurar."""
    df = pd.read_sql(
        """
        SELECT g.app_id, g.title, g.rating, g.positive_ratio, g.user_reviews,
               g.price_final, j.metadata->'tags' AS tags
        FROM game g
        LEFT JOIN game_jsonb j ON j.app_id = g.app_id
        WHERE g.user_reviews IS NOT NULL
        ORDER BY g.user_reviews DESC
        LIMIT 3000
        """,
        engine,
    )
    df["tag_list"] = df["tags"].apply(lambda t: t if isinstance(t, list) else [])
    df["tag_text"] = df["tag_list"].apply(lambda t: " ".join(t))

    # 1. JSONB etiket özellikleri (metin -> vektör)
    vectorizer = CountVectorizer(max_features=400)
    tag_matrix = vectorizer.fit_transform(df["tag_text"])

    # 2. İlişkisel sayısal özellikler (olumlu oran, fiyat, popülerlik)
    num_df = pd.DataFrame(
        {
            "positive_ratio": df["positive_ratio"].fillna(0).astype(float),
            "price_final": df["price_final"].fillna(0).astype(float).clip(0, 70),
            "log_reviews": np.log1p(df["user_reviews"].fillna(0).astype(float)),
        }
    )
    num_scaled = MinMaxScaler().fit_transform(num_df)

    # 3. İki özellik setini birleştir (Hibrit matris: JSONB etiketler + İlişkisel sütunlar)
    feature_matrix = hstack([tag_matrix, csr_matrix(num_scaled)]).tocsr()

    knn = NearestNeighbors(n_neighbors=6, metric="cosine")
    knn.fit(feature_matrix)
    return df, feature_matrix, knn


games_df, feature_matrix, knn_model = build_knn_recommender()

st.title("🎮 Steam Oyun Öneri Sistemi (PostgreSQL + ML)")

# 1. Veritabanı Özet Kartları
c1, c2, c3 = st.columns(3)
c1.metric("Toplam Oyun (game)", pd.read_sql("SELECT COUNT(*) FROM game", engine).iloc[0, 0])
c2.metric("Toplam İnceleme (reviews)", pd.read_sql("SELECT COUNT(*) FROM reviews", engine).iloc[0, 0])
c3.metric("Kayıtlı Öneri (recommendations)", pd.read_sql("SELECT COUNT(*) FROM recommendations", engine).iloc[0, 0])

st.divider()

# 2. CANLI BENZER OYUN ÖNERİ SİSTEMİ (Hibrit kNN + PostgreSQL)
st.subheader("🎯 Sevdiğin Oyunu Seç, Sana 5 Yeni Oyun Önerelim")

selected_title = st.selectbox(
    "PostgreSQL'den sevdiğin bir oyunu seç (yazarak arayabilirsin):",
    games_df["title"].tolist(),
)
selected_idx = games_df.index[games_df["title"] == selected_title][0]
selected_row = games_df.iloc[selected_idx]

tags_preview = ", ".join(selected_row["tag_list"][:8]) if selected_row["tag_list"] else "Etiket yok (sayısal özelliklerle eşleştiriliyor)"
st.caption(
    f"Seçilen Oyun: **{selected_title}** | Steam: **{selected_row['rating']}** (%{int(selected_row['positive_ratio'] or 0)}) | "
    f"Fiyat: **${float(selected_row['price_final'] or 0):.2f}** | Etiketler: `{tags_preview}`"
)

if st.button("🚀 Bana 5 Benzer Oyun Öner ve PostgreSQL'e Kaydet", type="primary"):
    distances, indices = knn_model.kneighbors(feature_matrix[selected_idx], n_neighbors=6)

    rec_list = []
    sample_user_id = int(pd.read_sql("SELECT user_id FROM users LIMIT 1", engine).iloc[0, 0])

    with engine.begin() as conn:
        rank = 1
        for dist, neighbor_idx in zip(distances[0], indices[0]):
            if neighbor_idx == selected_idx:
                continue  # Seçilen oyunun kendisini önerme
            rec_game = games_df.iloc[neighbor_idx]
            similarity = round(float(1.0 - dist), 4)

            conn.execute(
                text(
                    """
                    INSERT INTO recommendations (user_id, app_id, predicted_store, rank_position, model_name)
                    VALUES (:uid, :aid, :score, :rank, 'Hibrit kNN')
                    """
                ),
                {
                    "uid": sample_user_id,
                    "aid": int(rec_game["app_id"]),
                    "score": similarity,
                    "rank": rank,
                },
            )

            rec_list.append(
                {
                    "Sıra": rank,
                    "Önerilen Oyun": rec_game["title"],
                    "Benzerlik (%)": f"%{similarity * 100:.1f}",
                    "Steam Durumu": rec_game["rating"],
                    "Fiyat ($)": f"${float(rec_game['price_final'] or 0):.2f}",
                    "Etiketler": ", ".join(rec_game["tag_list"][:5]) if rec_game["tag_list"] else "-",
                }
            )
            rank += 1
            if rank > 5:
                break

    st.success(f"**{selected_title}** oyununa en benzer 5 farklı oyun bulundu ve PostgreSQL'e kaydedildi!")
    st.dataframe(pd.DataFrame(rec_list), use_container_width=True, hide_index=True)

st.divider()

# 3. PostgreSQL'e Kaydedilmiş Model Önerilerini Göster (ML -> DB -> UI)
st.subheader("📋 PostgreSQL `recommendations` Tablosundaki Son Kayıtlar")
recs_df = pd.read_sql(
    """
    SELECT r.rec_id, r.user_id, g.title AS onerilen_oyun, g.price_final AS fiyat,
           g.rating AS steam_durum, r.predicted_store AS skor, r.rank_position AS sira, r.model_name
    FROM recommendations r
    JOIN game g ON g.app_id = r.app_id
    ORDER BY r.rec_id DESC
    LIMIT 50
    """,
    engine,
)
st.dataframe(recs_df, use_container_width=True, hide_index=True)

st.divider()

# 4. İlişkisel Tablo vs JSONB Hız Karşılaştırması (Rapor için)
st.subheader("⚡ Veri Yapısı Performans Testi: İlişkisel vs JSONB")
if st.button("Hız Testini Çalıştır"):
    t0 = time.perf_counter()
    pd.read_sql("SELECT app_id, title, rating FROM game LIMIT 5000", engine)
    rel_ms = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    pd.read_sql(
        "SELECT app_id, metadata->>'description' AS desc, metadata->'tags' AS tags FROM game_jsonb LIMIT 5000",
        engine,
    )
    jsonb_ms = (time.perf_counter() - t0) * 1000

    col1, col2 = st.columns(2)
    col1.metric("İlişkisel Tablo (game) — 5.000 satır", f"{rel_ms:.1f} ms")
    col2.metric("JSONB Tablo (game_jsonb) — 5.000 satır", f"{jsonb_ms:.1f} ms")
