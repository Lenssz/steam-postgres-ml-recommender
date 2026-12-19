# Steam Oyun Öneri ve Beğeni Tahmin Sistemi (PostgreSQL + ML + Docker)

Docker üzerinde çalışan **PostgreSQL 16** veritabanı, **pgAdmin 4** ve **Streamlit + Makine Öğrenmesi** (`Random Forest` + `Hibrit kNN`) uygulamasını iki yönlü (`DB → ML → DB`) olarak entegre eden oyun öneri sistemi.

## Özellikler
- **Tam Docker Desteği (`Dockerfile` + `docker-compose.yml`):** PostgreSQL 16 (`steam_db`), pgAdmin 4 (`steam_pgadmin`) ve Streamlit web uygulaması (`steam_app`) konteynerler içinde izole olarak çalışır.
- **3NF İlişkisel + JSONB Hibrit Şema:** `users`, `game`, `reviews`, `recommendations` ve `game_jsonb` tabloları (PK/FK ilişkileri, B-Tree ve GIN indeksleri).
- **İki Yönlü Veri Akışı:** Eğitim ve canlı öneri verileri doğrudan SQL sorgularıyla PostgreSQL'den çekilir; model çıktıları tekrar `recommendations` tablosuna kaydedilir.
- **Makine Öğrenmesi Modelleri:**
  - `train_model.py`: **Random Forest Classifier** ile beğeni tahmini (`Accuracy: %85.58`, `Precision: %86.36`, `Recall: %98.59`, `F1-Score: %92.07`).
  - `app.py`: **Hibrit kNN (Cosine Similarity)** ile JSONB oyun etiketleri ve sayısal özellikleri birleştirerek canlı Top-5 benzer oyun önerisi.
- **Performans Karşılaştırması:** İlişkisel (`game`) vs `JSONB` (`game_jsonb`) okuma süresi testi ve `EXPLAIN ANALYZE` indeks analizi.

## Proje Yapısı
```text
├── Dockerfile                # Python 3.12 + Streamlit uygulama imajı
├── docker-compose.yml        # PostgreSQL 16, pgAdmin 4 ve Streamlit servisleri
├── .dockerignore             # Docker build dışında tutulan büyük/geçici dosyalar
├── load_data.py              # Kaggle Steam verisini PostgreSQL'e bir defalık aktarır
├── train_model.py            # PostgreSQL -> Random Forest -> recommendations tablosu
├── app.py                    # Streamlit arayüzü (Canlı Hibrit kNN öneri + hız testi)
├── requirements.txt          # Python bağımlılıkları
└── docs/
    ├── schema.sql            # PostgreSQL 16 tablo ve indeks tanımları
    ├── proje_raporu.pdf      # Proje raporu (PDF)
    ├── mimari_diyagramlar.md # Sistem mimarisi, veri akışı ve ER diyagramları
    └── medium_yazisi.md      # Medium blog yazısı
```

## Kurulum ve Çalıştırma (Docker Compose ile Tek Komut)

### 1. Konteynerleri Ayağa Kaldırın
```bash
docker compose up -d --build
```
Bu komut `postgres:16` (`docs/schema.sql` otomatik yüklenir), `pgadmin4` ve `Dockerfile` üzerinden derlenen `steam_app` konteynerlerini başlatır.

### 2. Veri Setini İndirin ve Veritabanına Yükleyin
Kaggle üzerinden [Game Recommendations on Steam](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam) veri setini indirip `data/` klasörüne çıkarın. Ardından lokal Python ortamında (`.venv`) veri yükleme ve model eğitimini çalıştırın:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python load_data.py
python train_model.py
```

### 3. Uygulamaya Erişim
- **Streamlit Web Arayüzü (Docker `steam_app`):** `http://localhost:8501`
- **pgAdmin 4 Yönetim Paneli (Docker `steam_pgadmin`):** `http://localhost:5050`
- **PostgreSQL 16 (Docker `steam_db`):** `localhost:5432` (DB: `steam_rec`, User: `postgres`, Pass: `1234`)

*(Not: Tüm Python scriptleri `POSTGRES_HOST` ortam değişkenini destekler; Docker içinde `postgres` / `host.docker.internal`, lokalde varsayılan olarak `localhost` adresine bağlanır.)*

## Proje Bağlantıları
- **Medium Yazısı:** https://medium.com/@ahmetselimcelik3/postgresql-ve-makine-%C3%B6%C4%9Frenmesini-birle%C5%9Ftirmek-steam-oyun-%C3%B6neri-sistemi-nas%C4%B1l-kurulur-62dfb00c618d
- **Çalışan Demo Videosu (YouTube):** https://youtu.be/rpXPZ8IvD5c
- **Mimari ve ER Diyagramları:** `docs/sistem_mimarisi.png`, `docs/er_diyagrami.png`
