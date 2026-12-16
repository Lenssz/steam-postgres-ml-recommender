# PostgreSQL ve Makine Öğrenmesini Birleştirmek: Steam Oyun Öneri Sistemi Nasıl Kurulur?

Veritabanı derslerinde çoğu zaman tabloları kurar, birkaç `SELECT` sorgusu yazar ve konuyu kapatırız. Makine öğrenmesi tarafında ise genelde Kaggle'dan bir CSV indirip `pandas.read_csv()` ile modeli eğitip bırakırız. Peki bu iki dünyayı gerçekten birleştirmek, yani veritabanını pasif bir depodan çıkarıp makine öğrenmesi modeliyle **iki yönlü** konuşan canlı bir sistem haline getirmek istersek süreç nasıl işliyor?

Bu yazıda, Docker üzerinde çalışan **PostgreSQL 16** ile Python tarafındaki **Random Forest** ve **kNN** modellerini nasıl entegre ettiğimi, 3NF ilişkisel tablolar ile `JSONB` yapısını nasıl karşılaştırdığımı ve gerçek veride karşılaştığım beklenmedik sorunları adım adım anlatacağım.

---

## Kullandığım Veri Seti ve Kurulum

Veri kaynağı olarak Kaggle'daki gerçek **Game Recommendations on Steam** veri setini kullandım. Veri seti 41 milyonun üzerinde inceleme içeriyor; lokal makinede rahat çalışabilmek için en aktif 100.000 incelemeyi, tüm oyunları ve oyunların etiketlerini (`tags`) Docker üzerindeki PostgreSQL 16'ya aktardım:

- **50.872** oyun (`game`)
- **98.803** kullanıcı (`users`)
- **100.000** kullanıcı incelemesi (`reviews`)
- **50.872** JSONB etiket dokümanı (`game_jsonb`)

Burada dikkat ettiğim en önemli kural şuydu: **CSV dosyalarını yalnızca ilk aktarımda (`load_data.py`) kullandım.** Eğitim, tahmin ve öneri aşamalarının tamamında veriler doğrudan SQL sorgularıyla PostgreSQL'den çekildi ve modelin ürettiği sonuçlar tekrar veritabanına kaydedildi.

---

## Veritabanı Tasarımı: Neden Hem 3NF Hem JSONB?

Tüm veriyi tek bir büyük tabloda tutmak yerine Üçüncü Normal Form (3NF) yaklaşımıyla tabloları ayırdım: `users`, `game`, `reviews` ve model çıktılarının yazıldığı `recommendations`. Tabloları `user_id` ve `app_id` Foreign Key kısıtlarıyla bağlayarak veri tekrarını ve tutarsız kayıt girişini engelledim.

Ancak Steam oyunlarının tür etiketleri (`"Survival"`, `"Open World"`, `"RPG"` gibi) her oyunda farklı sayıda geliyor; bir oyunda 5 etiket varken diğerinde 20 etiket olabiliyor. Bu tür değişken yapılı verileri sabit sütunlara zorlamak yerine PostgreSQL'in yerleşik **`JSONB`** tipini kullanarak ayrı bir `game_jsonb` tablosu oluşturdum.

*(İstersen buraya pgAdmin'deki tablo listesi veya ER diyagramı görselini ekleyebilirsin.)*

---

## İndeksler ve Veri Yapısı Gerçekten Ne Kadar Fark Ediyor?

Veritabanını kurduktan sonra `EXPLAIN ANALYZE` ile hem indeks etkisini hem de ilişkisel tablo ile JSONB arasındaki okuma hızını ölçtüm. Çıkan sonuçlar oldukça netti:

- `reviews` tablosunda `user_id` sütununa **B-Tree** indeks eklemeden önce tek bir kullanıcıyı aramak **2,679 ms** sürüyordu (*Sequential Scan*). İndeks eklendikten sonra sorgu *Index Scan*'e döndü ve **0,004 ms**'ye düştü (**~669 kat hızlanma**).
- `game_jsonb` içindeki `tags` dizisinde `"Survival"` etiketini aramak indeks yokken **7,279 ms** sürüyordu. **GIN** indeksi eklendikten sonra **1,449 ms**'ye indi (**~5 kat hızlanma**).
- Toplu okumada (50.872 satır) ilişkisel `game` tablosu **75,25 ms** sürerken, `game_jsonb` tablosu **309,07 ms** sürdü. JSONB her satırda ikili JSON yapısını ayrıştırdığı için toplu okumalarda yaklaşık **4 kat daha yavaş**; ama değişken yapılı etiket verilerinde sağladığı esneklik nedeniyle ikisini birlikte kullanmak en dengeli çözüm oldu.

---

## İki Aşamalı Makine Öğrenmesi: Random Forest ve Hibrit kNN

Sistemde iki tamamlayıcı model kurdum:

### 1. Beğeni Tahmini (`train_model.py` — Random Forest)
`reviews JOIN game` SQL sorgusuyla 100.000 incelemeyi PostgreSQL'den çektim. Oynama süresi (`hours`), oyunun olumlu oranı (`positive_ratio`), inceleme sayısı (`user_reviews`) ve fiyat (`price_final`) bilgilerini kullanarak kullanıcının oyunu önerip önermeyeceğini tahmin eden bir **Random Forest** modeli eğittim (%80 eğitim, %20 test).

Hiç görmediği 20.000 test incelemesi üzerinde elde ettiğim sonuçlar:
- **Accuracy:** %85,58
- **Precision:** %86,36
- **Recall:** %98,59
- **F1-Score:** %92,07

Modelin ürettiği olasılık skorları doğrudan PostgreSQL'deki `recommendations` tablosuna yazıldı.

### 2. Canlı Benzer Oyun Önerisi (`app.py` — Hibrit kNN)
Kullanıcı arayüzünü **Streamlit** ile hazırladım. Sayfa açıldığında `game LEFT JOIN game_jsonb` sorgusuyla en popüler 3.000 oyun PostgreSQL'den çekiliyor ve `@st.cache_resource` ile bellekte tutuluyor.

Burada gerçek veriyle çalışırken çok öğretici bir problemle karşılaştım: Kaggle veri setinde **GTA V** ve **Cyberpunk 2077** gibi +18 yaş doğrulamalı bazı popüler oyunların Steam sayfalarından etiketler çekilemediği için `tags` alanı boş (`[]`) gelmişti. Sadece etiketlere baksaydım bu oyunlar öneri sisteminin dışında kalacaktı.

Çözüm olarak **hibrit bir özellik vektörü** oluşturdum:
1. JSONB etiketlerini `CountVectorizer` ile sayısal vektöre çevirdim.
2. Sayısal sütunlarda uç fiyatları `[0, 70]` aralığında kırptım, inceleme sayısındaki dev farkı `np.log1p` ile yumuşattım ve `MinMaxScaler` ile hepsini `0–1` arasına normalize ettim.
3. İki matrisi birleştirip **kNN (`NearestNeighbors`, `metric="cosine"`)** ile seçilen oyuna en yakın **5 farklı oyunu** buldum.

Kullanıcı arayüzde bir oyun seçip butona bastığında önerilen 5 oyun hem ekranda gösteriliyor hem de `INSERT` ile doğrudan PostgreSQL `recommendations` tablosuna kaydediliyor. Örneğin *Unturned* (*Survival, Zombies, Open World, Free to Play*) seçildiğinde model *Nomad*, *Fallen Earth Classic* ve *No More Room in Hell* gibi birebir aynı türdeki oyunları %78–%84 benzerlikle öneriyor.

*(Buraya Streamlit arayüzünden bir öneri ekran görüntüsü ekleyebilirsin.)*

---

## Öğrendiklerim ve Neler Geliştirilebilir?

Bu projede en çok öne çıkan ders, veritabanı tasarımının makine öğrenmesi performansını doğrudan etkilediği oldu. Doğru normalizasyon ve indeksleme olmadan analitik sorgular hızla yavaşlıyor; eksik gerçek dünya verileriyle başa çıkmak için de hem veri temizleme hem hibrit özellik mühendisliği gerekiyor.

Projeyi daha ileri taşımak ve gerçek dünyada yüksek trafiğe ölçeklemek gerekirse şu adımlar eklenebilir:
- Eksik oyun etiketlerinin resmi Steam veya IGDB API'si ile tamamlanması,
- Olumlu incelemelerin baskınlığından kaynaklanan sınıf dengesizliği için `class_weight="balanced"` denenmesi,
- Yüksek trafikte PostgreSQL Read Replica + Redis önbellek katmanı eklenmesi ve benzerlik aramasının doğrudan veritabanı içinde `pgvector` ile yapılması.

Projenin tüm kodlarına ve Docker kurulum adımlarına GitHub deposundan ulaşabilirsiniz: https://github.com/Lenssz/steam-postgres-ml-recommender

---

*Etiketler (Medium'da Publish ederken ekleyebilirsin): `PostgreSQL`, `Machine Learning`, `Python`, `Data Engineering`, `Docker`*
