# Veritabanı ve Makine Öğrenmesi Entegrasyonu: PostgreSQL Tabanlı Steam Oyun Öneri ve Beğeni Tahmin Sistemi

---

## Kapak Sayfası

- **Üniversite / Bölüm:** Biruni Üniversitesi — Bilgisayar / Yazılım Mühendisliği *(gerekiyorsa düzenleyiniz)*
- **Ders Adı:** İleri Veritabanı Sistemleri / Modern Veritabanı Teknolojileri *(dersin tam adını yazınız)*
- **Proje Başlığı:** Veritabanı ve Makine Öğrenmesi Entegrasyonu: PostgreSQL ve JSONB Destekli Steam Oyun Öneri Sistemi
- **Öğrenci Adı Soyadı:** Ahmet Selim Çelik
- **Öğrenci Numarası:** 240404005
- **Tarih:** Aralık 2026

---

## Özet (Abstract)

Bu proje, modern ilişkisel veritabanı sistemlerinin yalnızca veri depolama amacıyla değil, makine öğrenmesi tabanlı analitik ve karar destek sistemleriyle **iki yönlü (bi-directional)** ve bütünleşik biçimde nasıl çalışabileceğini uygulamalı olarak göstermeyi amaçlamaktadır. Çalışmada Kaggle üzerinden temin edilen gerçek **Steam Oyun İncelemeleri ve Öneri Veri Seti** (*Game Recommendations on Steam*), Docker konteyneri üzerinde çalışan **PostgreSQL 16** veritabanına aktarılmıştır. Veritabanı, Üçüncü Normal Form (3NF) ilkelerine uygun ilişkisel tablolar (`users`, `game`, `reviews`, `recommendations`) ile yarı yapısal oyun etiketlerini barındıran doküman tabanlı **`game_jsonb`** (`JSONB`) tablosunu bir arada içeren hibrit bir şema olarak tasarlanmıştır. Toplamda **50.872 oyun**, **98.803 kullanıcı**, **100.000 kullanıcı incelemesi** ve **50.872 JSONB dokümanı** veritabanında saklanmıştır.

Makine öğrenmesi katmanında veriler herhangi bir CSV dosyasından okunmaksızın doğrudan SQL `JOIN` sorgularıyla PostgreSQL'den çekilmiştir. İki tamamlayıcı model geliştirilmiştir: (1) kullanıcıların oyunları beğenip beğenmeyeceğini tahmin eden **Random Forest sınıflandırıcısı** (%80 eğitim / %20 test ayrımıyla **%85,58 Accuracy**, **%86,36 Precision**, **%98,59 Recall** ve **%92,07 F1-Score** elde etmiştir) ve (2) JSONB oyun etiketleri ile ilişkisel sayısal özellikleri birleştirerek en benzer 5 farklı oyunu canlı öneren **Hibrit kNN (Cosine Similarity)** modeli. Her iki modelin ürettiği tahmin ve öneriler yalnızca arayüzde gösterilmekle kalmamış, tekrar PostgreSQL `recommendations` tablosuna kaydedilerek Streamlit web arayüzü üzerinden canlı sunulmuştur. Ayrıca yapılan performans ölçümlerinde ikincil **B-Tree** indekslerinin kullanıcı sorgularını **2,679 ms'den 0,004 ms'ye (~669x hızlanma)**, **GIN** indeksinin JSONB etiket filtrelemesini **7,279 ms'den 1,449 ms'ye (~5x hızlanma)** düşürdüğü; toplu okuma senaryosunda ise ilişkisel `game` tablosunun (`75,25 ms`) JSONB tablosuna (`309,07 ms`) kıyasla yaklaşık **4,1 kat daha hızlı** olduğu deneysel olarak gözlemlenmiştir.

---

## 1. Giriş

Günümüz veri yoğun yazılım sistemlerinde (e-ticaret, dijital oyun mağazaları, içerik akış platformları) veritabanları artık sadece kayıt ekleme ve okuma yapan pasif depolar değildir; makine öğrenmesi modelleriyle sürekli veri alışverişi yapan analitik karar destek altyapılarının merkezinde yer almaktadır. Steam gibi on binlerce oyun ve milyonlarca kullanıcı etkileşimi barındıran platformlarda kullanıcıya doğru oyunu önerebilmek, hem yapısal verilerin (fiyat, olumlu oy oranı, oynama süresi) hem de yarı yapısal verilerin (oyun etiketleri/tags) verimli biçimde depolanmasını ve sorgulanmasını gerektirir.

Bu projede veritabanı yönetim sistemi olarak **PostgreSQL 16** tercih edilmiştir. PostgreSQL; tam ACID uyumluluğu, güçlü ilişkisel bütünlük (Primary Key / Foreign Key), zengin indeksleme mekanizmaları (B-Tree, GIN, GiST) ve yerleşik **JSONB** desteği sayesinde hem geleneksel ilişkisel sistemlerin güvenilirliğini hem de doküman tabanlı NoSQL sistemlerin esnekliğini tek bir motorda sunmaktadır. Gerçek dünyada finansal sistemlerden (ödeme ve risk analitiği) büyük ölçekli web platformlarına (Instagram, Reddit, Spotify analitik servisleri) kadar çok geniş bir yelpazede kullanılmaktadır.

Bu çalışma kapsamında şu teknik sorulara uygulamalı yanıt aranmıştır:
1. İlişkisel bir veritabanı ile makine öğrenmesi modelleri arasında CSV bağımlılığı olmadan **iki yönlü (`DB → ML → DB`)** bir veri akışı nasıl kurulur?
2. İlişkisel 3NF tablolar ile doküman tabanlı `JSONB` yapısının veri işleme ve sorgulama süreleri üzerindeki performans farkı nedir?
3. B-Tree ve GIN indeksleri analitik sorgu planlarını (*Sequential Scan* vs *Index/Bitmap Scan*) ve yürütme sürelerini nasıl etkiler?

---

## 2. Sistem Mimarisi

Uygulama, **tek makine (lokal)** üzerinde ancak tüm temel bileşenleri **Docker konteynerlerinde izole edilmiş** katmanlı bir mimari ile geliştirilmiştir. Veritabanı (`steam_db`), yönetim paneli (`pgadmin`) ve Streamlit web uygulaması (`steam_app`, özel `Dockerfile` ile derlenen Python 3.12 imajı) `docker-compose.yml` üzerinden birlikte çalışabilmektedir.

### 2.1. Sistem Bileşenleri ve Protokoller
- **İstemci Katmanı (Web Tarayıcı):** Kullanıcı, Docker'da çalışan Streamlit arayüzüne **HTTP (`localhost:8501`)** üzerinden, veritabanı yönetim arayüzü pgAdmin 4'e ise **HTTP (`localhost:5050`)** üzerinden erişir.
- **Uygulama ve Önbellek (Cache) Katmanı (`app.py` — Docker `steam_app` / Streamlit):** `Dockerfile` (`FROM python:3.12-slim`) ile paketlenmiştir. `@st.cache_resource` dekoratörü ile uygulama içi bellek önbelleği sağlayarak Hibrit kNN modelinin her kullanıcı tıklamasında yeniden kurulmasını önler.
- **Makine Öğrenmesi Katmanı (`train_model.py` & `app.py` — Scikit-learn / SciPy):** Random Forest beğeni tahmin modeli (`model.joblib`) ve Hibrit kNN benzer oyun öneri modelini çalıştırır.
- **Veritabanı Erişim Katmanı (SQLAlchemy + psycopg2):** `POSTGRES_HOST` ortam değişkenini kullanarak Docker içinde `postgres` / `host.docker.internal`, lokalde ise `localhost` adresinden **TCP/IP tabanlı PostgreSQL Wire Protocol (port `5432`)** ile veritabanına bağlanır.
- **Veritabanı Katmanı (Docker — PostgreSQL 16 & pgAdmin 4):** `steam_db` konteyneri ilişkisel ve JSONB verilerini kalıcı volume üzerinde saklar; pgAdmin 4 konteyneri görsel yönetim ve `EXPLAIN ANALYZE` analizi sağlar.

### 2.2. Mimari Diyagram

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

    subgraph DockerHost["Docker Konteyner Katmanı (Tek Makine)"]
        PG[("PostgreSQL 16<br/>steam_db - Port 5432<br/>3NF Tablolar + JSONB")]
        PGA["pgAdmin 4<br/>Port 5050"]
    end

    Kaggle[("Kaggle Steam Veri Seti<br/>(CSV / JSON)")]

    Kaggle -->|"Tek Seferlik Aktarım"| ETL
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

### 2.3. İki Yönlü Veri Akışı
1. **Başlangıç Veri Aktarımı (`load_data.py`):** Ham Kaggle verileri yalnızca bir defaya mahsus PostgreSQL'e aktarılır.
2. **DB → ML:** `train_model.py`, `reviews JOIN game` SQL sorgusuyla 100.000 satırı doğrudan PostgreSQL'den çeker; `app.py` ise `game LEFT JOIN game_jsonb` sorgusuyla en popüler 3.000 oyunun özelliklerini ve etiketlerini çeker.
3. **ML → DB:** `train_model.py` tarafından üretilen 500 olasılıksal tahmin ile `app.py` üzerinden kullanıcının canlı olarak tetiklediği Top-5 benzer oyun önerileri `INSERT INTO recommendations` ile tekrar PostgreSQL'e yazılır.
4. **DB → UI:** Arayüz, `recommendations JOIN game ORDER BY rec_id DESC` sorgusuyla en güncel kayıtları veritabanından okuyarak kullanıcıya sunar.

---

## 3. Veritabanı Tasarımı

Veritabanı, veri tekrarını ve güncelleme anomalilerini ortadan kaldırmak amacıyla **Üçüncü Normal Form (3NF)** kurallarına göre tasarlanmış, değişken uzunluklu oyun etiketleri için ise hibrit bir **JSONB** tablosuyla desteklenmiştir.

### 3.1. Varlık-İlişki (ER) Diyagramı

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

### 3.2. Tablo Yapıları, Alan Tipleri ve Tasarım Gerekçeleri

| Tablo Adı | Satır Sayısı | Temel Sütunlar ve Tipler | İlişkiler (PK / FK) | Tasarım Gerekçesi |
|---|---:|---|---|---|
| `users` | 98.803 | `user_id (INTEGER)`, `products (INTEGER)`, `reviews_count (INTEGER)` | PK: `user_id` | Kullanıcı meta verilerini incelemelerden ayırarak 3NF normalizasyonu sağlar. |
| `game` | 50.872 | `app_id (INTEGER)`, `title (VARCHAR(255))`, `date_release (DATE)`, `rating (VARCHAR(64))`, `positive_ratio (INTEGER)`, `user_reviews (INTEGER)`, `price_final (NUMERIC(10,2))` | PK: `app_id` | Oyunların sabit şemalı sayısal ve metinsel niteliklerini saklar. Fiyat için kayan nokta yuvarlama hatasını önlemek adına `NUMERIC(10,2)` seçilmiştir. |
| `reviews` | 100.000 | `review_id (INTEGER)`, `app_id (INTEGER)`, `user_id (INTEGER)`, `is_recommended (BOOLEAN)`, `hours (NUMERIC(10,1))`, `review_date (DATE)` | PK: `review_id`, FK: `app_id → game`, `user_id → users` | Kullanıcı-oyun etkileşimlerini tutar. Foreign Key kısıtları ile geçersiz kullanıcı veya oyun kaydı girilmesi engellenir. |
| `recommendations` | 526+ | `rec_id (SERIAL)`, `user_id (INTEGER)`, `app_id (INTEGER)`, `predicted_store (DOUBLE PRECISION)`, `rank_position (SMALLINT)`, `model_name (VARCHAR(64))` | PK: `rec_id`, FK: `user_id → users`, `app_id → game` | ML modellerinin ürettiği tahmin ve önerileri kalıcı olarak depolar (`ML → DB`). `model_name` alanı farklı modellerin çıktılarını ayırt eder. |
| `game_jsonb` | 50.872 | `app_id (INTEGER)`, `metadata (JSONB)` | PK & FK: `app_id → game` | Her oyun için değişken sayıda etiket (`tags` dizisi) ve açıklama metnini ikili JSON (`JSONB`) biçiminde saklayarak ilişkisel-doküman kıyaslamasına olanak tanır. |

### 3.3. İndeks Tercihleri ve Performans Etkisi

Primary Key sütunları üzerinde PostgreSQL tarafından otomatik oluşturulan tekil B-Tree indekslerine ek olarak, analitik sorguları ve canlı filtrelemeyi hızlandırmak için şu ikincil indeksler eklenmiştir:
- **`idx_reviews_user` (B-Tree):** `reviews(user_id)` üzerinde kullanıcı bazlı inceleme taramalarını hızlandırır.
- **`idx_reviews_app` (B-Tree):** `reviews(app_id)` üzerinde oyun bazlı `JOIN` ve gruplama sorgularını hızlandırır.
- **`idx_recommendations_user` (B-Tree):** `recommendations(user_id)` üzerinde kullanıcıya ait önerilerin okunmasını hızlandırır.
- **`idx_game_jsonb_tags_gin` (GIN):** `game_jsonb((metadata->'tags'))` üzerinde JSONB dizisi içerisindeki etiket aramalarını (`@>` operatörü) hızlandırır.

`EXPLAIN ANALYZE` ile 5 tekrarın medyanı alınarak ölçülen gerçek indeks etkisi aşağıdadır:

| Test Sorgusu | İndeks Öncesi Süre & Plan | İndeks Sonrası Süre & Plan | Hızlanma |
|---|---|---|---|
| `reviews WHERE user_id = ?` | `2,679 ms` (`Seq Scan`) | **`0,004 ms`** (`Index Scan`) | **~669x** |
| `reviews WHERE app_id = ?` (4.115 satır) | `2,776 ms` (`Seq Scan`) | **`0,665 ms`** (`Bitmap Heap Scan`) | **~4,2x** |
| `game_jsonb WHERE metadata->'tags' @> '["Survival"]'` (3.265 satır) | `7,279 ms` (`Seq Scan`) | **`1,449 ms`** (`Bitmap Heap Scan`) | **~5,0x** |

---

## 4. Makine Öğrenmesi Entegrasyonu ve Veri Yapısı Analizi

### 4.1. Veritabanından Veri Çekme ve Ön İşleme
- **Random Forest (`train_model.py`):** Veriler doğrudan `SELECT r.user_id, r.app_id, r.hours, r.is_recommended, g.positive_ratio, g.user_reviews, g.price_final FROM reviews r JOIN game g ON g.app_id = r.app_id` sorgusuyla çekilmiştir. Eksik sayısal değerler `fillna(0)` ile temizlenmiş, hedef değişken `is_recommended` ikili (`0/1`) biçime dönüştürülmüş ve veri **%80 eğitim (80.000) / %20 test (20.000)** olarak bölünmüştür (`random_state=42`).
- **Hibrit kNN (`app.py`):** Veriler `game LEFT JOIN game_jsonb` sorgusuyla (`ORDER BY user_reviews DESC LIMIT 3000`) çekilmiştir. JSONB etiketleri `CountVectorizer(max_features=400)` ile seyrek vektöre dönüştürülmüş; ilişkisel sayısal sütunlarda fiyat aykırı değerleri `[0, 70]` aralığında kırpılmış (`.clip(0, 70)`), inceleme sayısındaki aşırı çarpıklık `np.log1p` ile yumuşatılmış ve `MinMaxScaler` ile `[0, 1]` aralığına normalize edilmiştir. İki matris `scipy.sparse.hstack` ile tek bir hibrit özellik vektöründe birleştirilmiştir.

### 4.2. Model Performans Sonuçları
`RandomForestClassifier(n_estimators=50, max_depth=8)` modelinin hiç görmediği 20.000 test incelemesi üzerindeki sonuçları:

| Metrik | Değer | Yorum |
|---|---:|---|
| **Accuracy** | **0,8558 (%85,58)** | Tüm test incelemelerinin %85,6'sı doğru sınıflandırılmıştır. |
| **Precision** | **0,8636 (%86,36)** | Modelin "beğenir" dediği kayıtların %86,4'ü gerçekten olumludur. |
| **Recall** | **0,9859 (%98,59)** | Gerçekte olumlu olan incelemelerin %98,6'sı yakalanmıştır. |
| **F1-Score** | **0,9207 (%92,07)** | Precision ve Recall arasında yüksek bir harmonik denge elde edilmiştir. |

Canlı öneri katmanında **Hibrit kNN (`NearestNeighbors(n_neighbors=6, metric="cosine")`)**, seçilen oyunun kendisini hariç tutarak (`neighbor_idx != selected_idx`) en yüksek Kosinüs Benzerliğine sahip **5 farklı oyunu** belirlemekte ve `recommendations` tablosuna kaydetmektedir. Örneğin `Unturned` (`Free to Play, Survival, Zombies, Multiplayer, Open World`) seçildiğinde *Nomad (%83,9)*, *Fallen Earth Classic (%83,9)* ve *No More Room in Hell (%78,3)* gibi aynı türdeki oyunlar önerilmektedir.

### 4.3. Veri Yapısının İşleme Süresine Etkisi (İlişkisel vs JSONB)
Aynı veri tabanı üzerinde ilişkisel `game` tablosu ile doküman tabanlı `game_jsonb` tablosundan veri okuma süreleri ölçülmüştür:

| Okuma Senaryosu | İlişkisel Tablo (`game`) | Doküman Tablosu (`game_jsonb`) | Fark |
|---|---:|---:|---:|
| 5.000 satır okuma (5 tekrar medyanı) | **9,66 ms** | **19,02 ms** | İlişkisel **~2,0x** daha hızlı |
| 50.872 satır tam okuma | **75,25 ms** | **309,07 ms** | İlişkisel **~4,1x** daha hızlı |

**Tartışma:** Sabit şemalı ilişkisel tablolarda sütun konumları disk sayfalarında belirli olduğu için toplu okuma ve ML özellik çıkarımı belirgin biçimde daha hızlıdır. `JSONB` ise her satırda ikili JSON yapısını çözümleyerek (`->`, `->>`) alt alanları çıkardığı için ek CPU ve bellek maliyeti yaratır. Buna karşın değişken uzunluklu etiket listelerinde (`tags`) şema değişikliği gerektirmemesi ve GIN indeksiyle etiket bazlı filtrelemede 5 kat hızlanabilmesi nedeniyle, bu projede olduğu gibi **sabit sayısal veriler için ilişkisel tablo + değişken metinsel etiketler için JSONB** hibrit yaklaşımı en dengeli çözümdür.

---

## 5. Uygulama ve Kurulum

### 5.1. Kullanılan Yazılımlar ve Sürümler
- **İşletim Sistemi:** macOS (Apple Silicon / ARM64)
- **Docker:** `29.8.0` (Docker Desktop)
- **Veritabanı:** PostgreSQL `16.16` (`postgres:16` resmi imajı) ve pgAdmin 4 (`dpage/pgadmin4`)
- **Python:** `3.12.3`
- **Python Kütüphaneleri:** `pandas 3.1.1`, `numpy 2.5.5`, `scikit-learn 1.9.1`, `scipy 1.18.1`, `SQLAlchemy 2.1.9`, `psycopg2-binary 2.9.13`, `streamlit 1.67.0`, `joblib`

### 5.2. Adım Adım Kurulum Kılavuzu

1. **Projeyi klonlayın ve tüm servisleri Docker Compose ile başlatın:**
   ```bash
   git clone https://github.com/Lenssz/steam-postgres-ml-recommender.git
   cd steam-postgres-ml-recommender
   docker compose up -d --build
   ```
   *(Bu komut PostgreSQL 16, pgAdmin 4 ve `Dockerfile` üzerinden derlenen `steam_app` Streamlit konteynerini başlatır; `docs/schema.sql` dosyası veritabanına otomatik uygulanır.)*

2. **Kaggle veri setini indirin ve PostgreSQL'e aktarın:**
   Kaggle'dan *Game Recommendations on Steam* veri setini (`games.csv`, `users.csv`, `recommendations.csv`, `games_metadata.json`) proje içindeki `data/` klasörüne çıkarın, ardından Python sanal ortamında veri yükleme ve model eğitimini çalıştırın:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   python load_data.py
   python train_model.py
   ```

3. **Arayüze ve pgAdmin'e erişin:**
   - **Streamlit Web Arayüzü (Docker `steam_app`):** `http://localhost:8501`
   - **pgAdmin 4 (Docker):** `http://localhost:5050`

---

## 6. Sonuç ve Değerlendirme

Bu çalışmada PostgreSQL 16 ile Scikit-learn tabanlı makine öğrenmesi modelleri arasında tam bütünleşik, iki yönlü bir veri akışı başarıyla kurulmuştur. Sistem; gerçek Steam verileri üzerinde %85,58 doğruluk ve %92,07 F1 skoru ile beğeni tahmini yapabilmekte, aynı zamanda kullanıcıların seçtiği oyunlara en benzer 5 oyunu canlı olarak üretip veritabanına kaydedebilmektedir.

### Güçlü Yönler
- **İki Yönlü Entegrasyon:** Eğitim, tahmin ve öneri süreçlerinin tamamı doğrudan PostgreSQL üzerinden çalışmaktadır.
- **Hibrit Veri Modeli:** Hem 3NF ilişkisel bütünlük hem de JSONB esnekliği aynı veritabanında birleştirilmiş, performans farkları somut olarak ölçülmüştür.
- **Tekrarlanabilir Kurulum:** Docker konteynerleri ve `requirements.txt` sayesinde proje başka bir makinede dakikalar içinde ayağa kaldırılabilir.

### Zayıf Yönler ve Kısıtlar
- **Veri Seti Eksikleri:** Ham Kaggle verisinde yaş doğrulamasına (+18) takılan bazı AAA oyunların (ör. *Grand Theft Auto V*, *Cyberpunk 2077*) `tags` alanı boş (`[]`) gelmiştir. Bu oyunlarda Hibrit kNN yalnızca sayısal özelliklere (fiyat, olumlu oran, popülerlik) dayandığından tür eşleşmesi zayıflamaktadır.
- **Sınıf Dengesizliği (Class Imbalance):** Steam incelemelerinin büyük çoğunluğu olumlu olduğu için Random Forest modelinde Recall (%98,59) çok yüksek, negatif sınıf ayrımı ise görece daha zayıftır.

### Geliştirme Önerileri ve Ölçeklenebilirlik Değerlendirmesi
- **Eksik Etiket Tamamlama ve Sınıf Dengeleme:** Resmi Steam Web API / IGDB API entegrasyonu ile eksik etiketler doldurulabilir; Random Forest için `class_weight="balanced"` veya SMOTE uygulanabilir.
- **Gerçek Dünya Ölçeklenebilirliği:** Milyonlarca eşzamanlı kullanıcıya ulaşan üretim ortamlarında PostgreSQL okuma yükü **Read Replica** düğümleri ve **Redis** önbellek katmanı ile dağıtılabilir. Benzerlik aramaları Python belleği yerine doğrudan PostgreSQL içerisinde **`pgvector`** eklentisi (HNSW vektör indeksi) ile yapılabilir; model eğitimi ise web arayüzünden ayrılarak zamanlanmış bir batch pipeline (ör. Apache Airflow) olarak çalıştırılabilir.

---

## 7. Kaynakça

- Breiman, L. (2001). Random forests. *Machine Learning*, 45(1), 5–32. https://doi.org/10.1023/A:1010933404324
- Codd, E. F. (1970). A relational model of data for large shared data banks. *Communications of the ACM*, 13(6), 377–387. https://doi.org/10.1145/362384.362685
- Docker Inc. (2025). *Docker documentation*. https://docs.docker.com/
- Kozyriev, A. (2023). *Game recommendations on Steam* [Data set]. Kaggle. https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam
- Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, É. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.
- PostgreSQL Global Development Group. (2025). *PostgreSQL 16 documentation: JSON types and GIN indexes*. https://www.postgresql.org/docs/16/
- Streamlit Inc. (2025). *Streamlit documentation*. https://docs.streamlit.io/

---

## 8. Proje Bağlantıları ve Teslim Ekleri

- **GitHub Deposu:** https://github.com/Lenssz/steam-postgres-ml-recommender
- **Medium Yazısı:** https://medium.com/@ahmetselimcelik3/postgresql-ve-makine-%C3%B6%C4%9Frenmesini-birle%C5%9Ftirmek-steam-oyun-%C3%B6neri-sistemi-nas%C4%B1l-kurulur-62dfb00c618d
- **Çalışan Demo Videosu (YouTube):** https://youtu.be/rpXPZ8IvD5c
- **Mimari ve Veritabanı Diyagram Dosyaları:** `docs/sistem_mimarisi.png`, `docs/er_diyagrami.png`
