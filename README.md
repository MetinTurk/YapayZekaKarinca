# Tarihî Yarımada Rota Planlayıcı

İstanbul’da bir günde gezdirilecek 15 tarihî mekân için kısa bir sürüş rotası arayan bir Streamlit uygulaması. Mekânların koordinatları ve araç yolu mesafeleri **Google Maps API** ile alınır, ziyaret sırası **Karınca Kolonisi Optimizasyonu (ACO)** ile bulunur, rota **OpenStreetMap** haritası üzerinde çizilir. ACO sezgiseldir; küresel en kısa rotayı garanti etmez.

Senaryo 6 · Metin Türk · 2312721056

## Özellikler

- 15 tarihî durak (Yedikule Hisarı, Ayasofya, Topkapı Sarayı, Kapalıçarşı…). Durak adları ve Google Place ID’leri `locations.json` içindedir.
- Google Places API ile adres ve koordinat, Google Routes API ile **yönlü araç yolu mesafe matrisi** (15 × 15).
- Python ile yazılmış ACO. Alpha, beta, buharlaşma oranı, karınca sayısı ve iterasyon sayısı arayüzden ayarlanır.
- OpenStreetMap üzerinde numaralı duraklar ve Google’ın verdiği gerçek yol çizgisi, tahmini sürüş süresi, ziyaret sırası ve mesafe matrisi tablosu.
- İterasyonlara göre en iyi mesafe grafiği.
- API anahtarı yalnızca yerel `.env` dosyasında durur ve `.gitignore` ile korunur.

## Kurulum

Python 3.12 ile PowerShell’de aşağıdaki komutları çalıştır.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run main.py
```

Uygulama `http://localhost:8501` adresinde açılır. Anahtar olmadan **Örnek veri** modu çalışır: yapay mesafelerle ACO akışını ve grafikleri gösterir, harita yerine şematik bir çizim kullanır.

## Canlı Google Maps verisi

1. Google Cloud’da bir proje oluştur, faturalandırma hesabını bağla ve şu iki hizmeti etkinleştir: **Routes API** ve **Places API (New)**.
2. Bu iki API ile sınırlı bir API anahtarı oluştur. [Routes kurulumu](https://developers.google.com/maps/documentation/routes/get-api-key)
3. `.env.example` dosyasını `.env` olarak kopyala ve anahtarı yaz:

   ```
   GOOGLE_MAPS_API_KEY=buraya_kendi_anahtarin
   ```

   `.env` dosyası `.gitignore` içindedir, GitHub’a gönderilmez. İstersen anahtarı ortam değişkeni olarak da verebilirsin.
4. Uygulamada **Canlı Google Maps** kaynağını seç ve **Rotayı hesapla** düğmesine bas.

Maliyeti sınırlamak için Google Cloud’da Compute Route Matrix kotasını **eleman/gün** cinsinden düşük tutmak iyi olur. Tek bir 15 × 15 matris 225 elemandır.

### Yerel önbellek

İlk canlı hesaplamada 15 koordinat ve 225 elemanlı matris Google’dan alınır ve `.cache/google_live.json` dosyasına yazılır. Sonraki hesaplamalarda geçerli matris tekrar istenmez. ACO farklı bir ziyaret sırası bulursa bu sıranın yol çizgisi ve sürüş süresi için ek bir Compute Routes isteği yapılabilir; aynı sıranın güzergâhı da önbellekten kullanılır. Önbellek yalnızca senin bilgisayarında durur, `.gitignore` içindedir ve API anahtarını içermez. Yeniden çekmek için kenar çubuğundaki **Google verisini yeniden çek** düğmesini kullan. Bu düğme eksik veya hatalı önbellek varken de kullanılabilir.

Matris ve koordinatlar önbellekteyse API anahtarı olmadan da ACO çalışır. Yol çizgisi alınamazsa haritadaki kesikli çizgiler yalnızca ziyaret sırasını gösterir; gerçek araç yolu olarak sunulmaz. Ekrandaki bacak mesafeleri her zaman üstteki **Matris toplamı** ile aynı matrise dayanır. Google güzergâhının mesafesi ayrıca gösterilir.

**Demo Key**, Compute Route Matrix hizmetini kapsamaz. HTTP 403 alırsan kendi Google Cloud projenin Routes API yetkili standart anahtarını kullan. Anahtarı sohbet, kaynak kodu veya notebook çıktısına yazma.

Ham Google API yanıtlarını içeren `.cache/` ve gizli `.env` dosyaları depoya gönderilmez. Notebook'un kaydedilmiş çıktıları ve `docs/evidence/` içindeki uygulama görüntüleri hesaplanan sonucu belgelemek için tutulur. Yeni bir bilgisayarda canlı hesabı tekrarlamak için kendi Google anahtarın gerekir.

## Model ve sonuçlar

4 Aralık 2026 tarihinde kişisel Google Cloud projesiyle 15 mekânın adı, adresi ve koordinatı yeniden doğrulandı; 225 elemanlı gerçek Google Routes matrisi alındı. Varsayılan ayarlarla matris toplamı **19,702 km**, Google’ın aynı sıra için çizdiği bütün güzergâh **24,610 km**, tahmini sürüş süresi **1 saat 38 dakika** olarak doğrulandı. Bunlar anlık yol verisine ve model ayarlarına bağlı sonuçlardır. Uygulama iki mesafeyi ayrı metriklerde gösterir.

- Mesafe matrisinin satırları çıkış, sütunları varış noktasıdır. Yollar tek yönlü olabildiği için A → B ile B → A mesafesi farklı olabilir.
- **Açık rota:** Karınca herhangi bir duraktan başlar, 15 durağın her birine bir kez uğrar ve son durakta durur. Son duraktan başa dönüş mesafesi eklenmez. Çıktı 15 durak ve 14 sürüş bacağıdır.
- **Durak seçimi:** Karınca i durağındayken gidilmemiş j durağını seçme ağırlığı `feromon[i][j]^α × (1 / mesafe[i][j])^β` ile orantılıdır. α büyüdükçe karıncalar eski izleri, β büyüdükçe yakın durakları tercih eder.
- **Feromon güncelleme:** Her iterasyonda feromonun `buharlaşma` oranı kadarı silinir. Her karınca geçtiği yönlü bağlantılara `1 / rota uzunluğu` kadar feromon bırakır.
- Grafik, her iterasyona kadar bulunan **en küçük** mesafeyi gösterir, bu yüzden hiç yükselmez.
- **Matris toplamı** optimizasyon maliyetidir. Google’ın bütün güzergâh için verdiği toplam, yol bağlantılarına göre bundan farklı olabilir. Tahmini süre trafik verisi kullanılmadan, araç sürüşü için hesaplanır. Ziyaret ve yürüme süreleri dahil değildir.

### Doğrulama

- 4 duraklı örnekte ACO, tüm sıralamaları deneyen tam taramayla aynı sonucu verir (`teslim.ipynb`).
- 15 duraklı örnekte durakların tekliği, açık rota toplamı, tekrarlanabilirlik ve yakınsama kontrol edilir.
- `teslim.ipynb` içindeki parametre deneyi, farklı alpha, beta, buharlaşma ve karınca/iterasyon ayarlarını beş rastgelelik tohumuyla karşılaştırır.

Otomatik testler Google'a istek göndermez:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Notebook'u bütün hücreleri çalıştırılmış çıktılarla yeniden kaydetmek için:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts\execute_notebook.py
```

Notebook'un başlangıç deneyi geçerli canlı matris yoksa açıkça etiketlenmiş örnek veri kullanır. Sonraki **Gerçek Google verisi ve uygulama kanıtları** bölümü ise gerçek ham Google yanıtını zorunlu tutar; örnek veriyi kanıt olarak kabul etmez. Canlı veriyi önce uygulamadan al veya notebook'taki `FETCH_LIVE_IF_MISSING` seçeneğini kullan. Güncel kontrol sonuçları `DOGRULAMA.md` dosyasındadır. Google Cloud üzerinden izlenen kurulum adımları ve referans depo karşılaştırması `REFERANS_INCELEME.md` içindedir.

### Notebook ve ekran görüntüleri

[`teslim.ipynb`](teslim.ipynb) içindeki kanıt hücreleri 225 elemanlı ham Google yanıtından matrisi yeniden kurar; 15 benzersiz durağı, 14 sürüş bacağını, toplam mesafeyi, yakınsamayı ve Google yol çizgisini/süresini doğrular. Tam 15×15 matris ile bacak karşılaştırma tablosu kaydedilmiş çıktılarda bulunur. Dört gerçek tarayıcı görüntüsü notebook'a gömülüdür; GitHub'da yerel dosyalara veya API anahtarına ihtiyaç duymadan görüntülenebilir.

![Gerçek Google verisiyle canlı rota sonucu](docs/evidence/01-canli-rota.jpg)

![Gerçek Google matrisinde ACO yakınsaması](docs/evidence/02-yakinsama.jpg)

Diğer kanıtlar: [Google konumları](docs/evidence/03-google-konumlar.jpg), [Google sürüş matrisi](docs/evidence/04-google-matris.jpg). Yakalama zamanı, kullanılan parametreler ve görüntü SHA-256 değerleri [manifest.json](docs/evidence/manifest.json) içinde kayıtlıdır. Bu özetler dosyaların tutarlılığını kontrol eder; Google verisine ait bir dijital imza değildir.

## Dosyalar

| Dosya | İçerik |
| --- | --- |
| `main.py` | Streamlit arayüzü, OpenStreetMap haritası, grafikler |
| `aco.py` | Yönlü açık rota için ACO (parametreler, karınca döngüsü, feromon güncelleme) |
| `google_maps.py` | Google Places ve Routes istekleri, yol çizgisi çözme |
| `live_cache.py` | Google verisinin yerel önbelleği |
| `locations.json` | 15 tarihî durak ve Google Place ID’leri |
| `demo_data.py` | Örnek veri modu için şematik noktalar ve yapay mesafeler |
| `teslim.ipynb` | Öğrenci bilgileri, doğrulama, 15 durakla deney, parametre denemesi |
| `PRD.md` | Senaryo, gereksinimler ve kabul ölçütleri |
| `.env.example` | Anahtar değişkeni şablonu (gerçek anahtar yok) |
| `tests/` | Algoritma, API verisi, önbellek ve Streamlit regresyon testleri |
| `scripts/execute_notebook.py` | Notebook'u etkin Python ortamında çalıştırıp çıktıları kaydeder |
| `requirements-dev.txt` | Notebook çalıştırmak için ek bağımlılıklar |
| `DOGRULAMA.md` | Dokümana uygunluk, giderilen hatalar ve kalan işler |
| `docs/evidence/` | Dört gerçek uygulama ekran görüntüsü ve yakalama manifesti |

Harita © [OpenStreetMap katkıcıları](https://www.openstreetmap.org/copyright). Google Maps verileri için [Kullanım koşulları](https://www.google.com/help/terms_maps/) · [Gizlilik](https://policies.google.com/privacy).
