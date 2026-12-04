# Tarihî Yarımada Rota Planlayıcı

İstanbul’da bir günde gezdirilecek 15 tarihî mekân için en kısa sürüş rotasını bulan bir Streamlit uygulaması. Mekânların koordinatları ve araç yolu mesafeleri **Google Maps API** ile alınır, ziyaret sırası **Karınca Kolonisi Optimizasyonu (ACO)** ile bulunur, rota **OpenStreetMap** haritası üzerinde çizilir.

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

İlk canlı hesaplamada 15 koordinat ve 225 elemanlı matris Google’dan alınır ve `.cache/google_live.json` dosyasına yazılır. Sonraki hesaplamalar (ACO ayarlarını değiştirmek, sayfayı yenilemek, uygulamayı yeniden başlatmak) Google’a yeni istek göndermez. Böylece günlük kota harcanmaz. Önbellek yalnızca senin bilgisayarında durur, `.gitignore` içindedir ve API anahtarını içermez. Yeniden çekmek için kenar çubuğundaki **Google verisini yeniden çek** düğmesini kullan.

> Google Maps Platform şartları gereği Google verisi depoya konmaz. Bu yüzden repoda yalnızca durak adları ve Place ID’leri bulunur. Notebook’un çıktıları, bu verilerle hesaplanmış rota ve toplam mesafeyi gösterir.

## Model ve sonuçlar

- Mesafe matrisinin satırları çıkış, sütunları varış noktasıdır. Yollar tek yönlü olabildiği için A → B ile B → A mesafesi farklı olabilir.
- **Açık rota:** Karınca herhangi bir duraktan başlar, 15 durağın her birine bir kez uğrar ve son durakta durur. Son duraktan başa dönüş mesafesi eklenmez. Çıktı 15 durak ve 14 sürüş bacağıdır.
- **Durak seçimi:** Karınca i durağındayken gidilmemiş j durağını seçme ağırlığı `feromon[i][j]^α × (1 / mesafe[i][j])^β` ile orantılıdır. α büyüdükçe karıncalar eski izleri, β büyüdükçe yakın durakları tercih eder.
- **Feromon güncelleme:** Her iterasyonda feromonun `buharlaşma` oranı kadarı silinir. Her karınca geçtiği yönlü bağlantılara `1 / rota uzunluğu` kadar feromon bırakır.
- Grafik, her iterasyona kadar bulunan **en küçük** mesafeyi gösterir, bu yüzden hiç yükselmez.
- **Matris toplamı** optimizasyon maliyetidir. Google’ın bütün güzergâh için verdiği toplam, yol bağlantılarına göre bundan farklı olabilir. Tahmini süre trafik verisi kullanılmadan, araç sürüşü için hesaplanır. Ziyaret ve yürüme süreleri dahil değildir.

### Doğrulama

- 4 duraklı örnekte ACO, tüm sıralamaları deneyen tam taramayla aynı sonucu verir (`teslim.ipynb`).
- 15 duraklı yapay matriste Held-Karp ile bulunan kesin en iyi sonuca ACO varsayılan ayarlarla ortalama yüzde 1’den az uzaklıkta kaldı.
- `teslim.ipynb` içindeki parametre deneyi, feromonsuz (α = 0) ya da mesafe bilgisiz (β = 0) karıncaların belirgin şekilde daha kötü rota bulduğunu gösterir.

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

Harita © [OpenStreetMap katkıcıları](https://www.openstreetmap.org/copyright). Google Maps verileri için [Kullanım koşulları](https://www.google.com/help/terms_maps/) · [Gizlilik](https://policies.google.com/privacy).
