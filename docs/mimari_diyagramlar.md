# Mimari ve Veritabanı Diyagramları

## 1. Sistem Mimarisi (Bileşenler ve Protokoller)

```mermaid
flowchart LR
    subgraph Client["İstemci Katmanı"]
        Browser["Web Tarayıcı<br/>(Streamlit UI & pgAdmin)"]
    end

    subgraph AppLayer["Uygulama ve ML Katmanı (Python 3.12)"]
        UI["Streamlit Arayüzü<br/>(app.py - Port 8501)<br/>@st.cache_resource Cache"]
        KNN["Hibrit kNN Modeli<br/>(Cosine Similarity)"]
        RF["Random Forest Eğitimi<br/>(train_model.py -> model.joblib)"]
        ETL["Tek Seferlik Veri Yükleyici<br/>(load_data.py)"]
    end

    subgraph DockerHost["Docker Konteyner Katmanı (Lokal Tek Makine)"]
        PG[("PostgreSQL 16<br/>steam_db - Port 5432<br/>3NF Tablolar + JSONB")]
        PGA["pgAdmin 4<br/>Port 5050"]
    end

    Kaggle[("Kaggle Steam Veri Seti<br/>(CSV / JSON)")]

    Kaggle -->|"Tek Seferlik Yükleme"| ETL
    ETL -->|"SQLAlchemy / TCP 5432"| PG
    PG -->|"SQL JOIN (DB -> ML)"| RF
    RF -->|"INSERT recommendations (ML -> DB)"| PG
    PG -->|"SQL LEFT JOIN (game + game_jsonb)"| UI
    UI <--> KNN
    UI -->|"INSERT 5 Canlı Öneri (ML -> DB)"| PG
    Browser <-->|"HTTP (Port 8501)"| UI
    Browser <-->|"HTTP (Port 5050)"| PGA
    PGA <-->|"TCP 5432"| PG
```

## 2. İki Yönlü Veri Akışı (Sequence Diagram)

```mermaid
sequenceDiagram
    actor User as Kullanıcı (Tarayıcı)
    participant UI as Streamlit (app.py)
    participant Cache as Cache (@st.cache_resource)
    participant ML as Hibrit kNN / Random Forest
    participant DB as PostgreSQL 16 (Docker)

    Note over ML,DB: Çevrimdışı Eğitim ve Değerlendirme (train_model.py)
    ML->>DB: SELECT reviews JOIN game (100.000 satır)
    DB-->>ML: İlişkisel eğitim/test verisi
    ML->>ML: Ön işleme + %80/%20 Split + Random Forest
    ML->>DB: INSERT 500 tahmin -> recommendations

    Note over User,DB: Canlı Öneri Akışı (app.py)
    User->>UI: Oyun seçer ve "5 Benzer Oyun Öner" tıklar
    UI->>Cache: Hazır Hibrit kNN modelini al
    Cache->>DB: (İlk açılışta) SELECT game LEFT JOIN game_jsonb
    DB-->>Cache: 3.000 popüler oyun + JSONB tags
    UI->>ML: Seçilen oyun vektörü ile kneighbors(k=6)
    ML-->>UI: En benzer 5 farklı oyun + Cosine skoru
    UI->>DB: INSERT 5 öneri -> recommendations
    UI->>DB: SELECT recommendations JOIN game ORDER BY rec_id DESC
    DB-->>UI: Güncel öneri listesi
    UI-->>User: 5 öneri + güncel PostgreSQL tablosu
```

## 3. Veritabanı Varlık-İlişki (ER) Diyagramı

```mermaid
erDiagram
    users ||--o{ reviews : "yazar (1:N)"
    game ||--o{ reviews : "alir (1:N)"
    users ||--o{ recommendations : "onerilir (1:N)"
    game ||--o{ recommendations : "onerilen_oyun (1:N)"
    game ||--|| game_jsonb : "etiket_dokumani (1:1)"

    users {
        integer user_id PK
        integer products
        integer reviews_count
    }

    game {
        integer app_id PK
        varchar title
        date date_release
        varchar rating
        integer positive_ratio
        integer user_reviews
        numeric price_final
    }

    reviews {
        integer review_id PK
        integer app_id FK
        integer user_id FK
        boolean is_recommended
        numeric hours
        date review_date
    }

    recommendations {
        serial rec_id PK
        integer user_id FK
        integer app_id FK
        double predicted_store
        smallint rank_position
        varchar model_name
    }

    game_jsonb {
        integer app_id PK, FK
        jsonb metadata
    }
```
