# Steam Oyun Öneri ve Beğeni Tahmin Sistemi (PostgreSQL + ML)

Docker üzerinde çalışan **PostgreSQL 16** veritabanı ile Python makine öğrenmesi modellerini (**Random Forest** ve **Hibrit kNN**) iki yönlü (`DB → ML → DB`) olarak entegre eden oyun öneri uygulaması.

## Özellikler
- **3NF İlişkisel + JSONB Hibrit Şema:** `users`, `game`, `reviews`, `recommendations` ve `game_jsonb` tabloları (PK/FK ilişkileri, B-Tree ve GIN indeksleri).
- **İki Yönlü Veri Akışı:** Eğitim ve canlı öneri verileri doğrudan SQL sorgularıyla PostgreSQL'den çekilir; model çıktıları tekrar `recommendations` tablosuna kaydedilir.
- **Makine Öğrenmesi Modelleri:**
  - `train_model.py`: **Random Forest Classifier** ile beğeni tahmini (`Accuracy: %85.58`, `Precision: %86.36`, `Recall: %98.59`, `F1-Score: %92.07`).
  - `app.py`: **Hibrit kNN (Cosine Similarity)** ile JSONB oyun etiketleri ve sayısal özellikleri birleştirerek canlı Top-5 benzer oyun önerisi.
- **Performans Karşılaştırması:** İlişkisel (`game`) vs `JSONB` (`game_jsonb`) okuma süresi testi ve `EXPLAIN ANALYZE` indeks analizi.

## Proje Yapısı
```text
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

## Kurulum ve Çalıştırma

### 1. Python Ortamı
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. PostgreSQL 16 ve pgAdmin 4 (Docker)
```bash
docker run --name steam_db -e POSTGRES_DB=steam_rec \
  -e POSTGRES_PASSWORD=1234 -p 5432:5432 -d postgres:16

docker run --name steam_pgadmin -e PGADMIN_DEFAULT_EMAIL=admin@admin.com \
  -e PGADMIN_DEFAULT_PASSWORD=1234 -p 5050:80 -d dpage/pgadmin4
```

### 3. Tablo ve İndekslerin Oluşturulması
```bash
docker exec -i steam_db psql -U postgres -d steam_rec < docs/schema.sql
```

### 4. Veri Seti, Model Eğitimi ve Arayüz
Kaggle üzerinden [Game Recommendations on Steam](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam) veri setini indirip `data/` klasörüne çıkarın, ardından sırasıyla çalıştırın:
```bash
python load_data.py
python train_model.py
streamlit run app.py
```
Uygulama `http://localhost:8501`, pgAdmin 4 ise `http://localhost:5050` adresinde açılır.
