# Dokümana uygunluk ve doğrulama

Kontrol tarihi: 4 Aralık 2026. Kaynak: kullanıcının sağladığı `kko.docx`.

## Giderilen hatalar

| Bulgu | Düzeltme ve kontrol |
| --- | --- |
| Büyük ACO alpha/beta değerleri sayısal taşma yapabiliyordu | Aynı seçim olasılıklarını koruyan logaritmik ağırlıklar; aşırı parametrelerle test edildi |
| Kesirli karınca/iterasyon veya bozuk matris anlaşılır hata vermiyordu | Sayı, boyut, köşegen, sonluluk ve parametre doğrulaması |
| Ham Google matrisindeki negatif mesafe, yanlış indeks veya tekrar eden bağlantı kabul edilebiliyordu | Matris yanıtı kontrolü; eksik/ulaşılamayan bağlantılarla sonuç üretilmiyor |
| Kesik/bozuk Google polyline uygulamayı çökertebiliyordu | Çizgi biçimi ve koordinat aralığı doğrulaması |
| Bozuk önbellek verisi doğrudan harita ve ACO'ya gidiyordu | Matris, konum, güzergâh ve bacak sayısı doğrulaması |
| Önbellek yazımı kesilince mevcut veri kaybolabiliyordu | Geçici dosyaya yazıp atomik değiştirme; başarısız yazma testi |
| Aynı anda gelen matris istekleri kotayı tekrar harcayabiliyordu | Uygulama işlemi içindeki matris okuma/istek/yazma akışı kilitlendi |
| Önbellek yenileme düğmesi yalnızca tamamlanmış matris varsa görünüyordu | Eksik veya bozuk önbellek varken de yenileme yapılabiliyor |
| Ortam değişkeni ile dosyadaki farklı anahtar adlarının önceliği tutarsızdı | Ortam değişkenleri dosyadan önce okunuyor |
| Üstte matris toplamı, listede farklı Google güzergâh bacakları gösteriliyordu | Liste ve toplam aynı matrisi kullanıyor; Google güzergâh toplamı ayrı açıklanıyor |
| Yol çizgisi alınamadığında düz çizgi gerçek araç yolu gibi görünüyordu | Kesikli çizgi ve açık uyarı; süre alınamadıysa süre uydurulmuyor |
| Başarısız yeni canlı hesaplama eski başarılı sonucu göstermeye devam ediyordu | Yeni hesaplamada eski canlı sonuç temizleniyor |
| Tek iterasyonda grafiğin boş seçim katmanları tarayıcı uyarısı veriyordu | Açık ve sonlu grafik eksen aralıkları |
| Yeni ziyaret sırası için hiç Google isteği yapılmayacağı söyleniyordu | Matris önbelleği ile güzergâh önbelleği açıklamaları düzeltildi |
| Altair doğrudan bağımlılık olarak yazılmamıştı | `requirements.txt` içine eklendi |

## Doğrulama sonuçları

- 21 otomatik test: algoritma, küçük örnekte tam tarama, 15 benzersiz durak, 14 bacak, yönlü toplam, yakınsama değerinin yükselmemesi, rastgelelik tohumu, bozuk veri, atomik önbellek ve Streamlit ekran akışları.
- Google kotası otomatik testlerde tüketilmedi; canlı veri testlerinde geçici dosyalar ve taklit yanıtlar kullanıldı. Yapay test matrisi gerçek Google önbelleğine yazılmadı.
- Chrome'da örnek veri hesabı, parametre değişimi, tek iterasyon, durak/matris sekmeleri ve canlı API hata akışı kontrol edildi. Varsayılan örnek sonuç: 15 durak, 17,70 km.
- Eski demo anahtarıyla HTTP 403 hata akışı doğrulandı. Ardından kullanıcının açık onayıyla Cloud'daki mevcut standart anahtar yerel `.env` dosyasına aktarıldı ve pano temizlendi.
- `karinca-rota-odevi` projesinde Routes API açık bulundu; Places API (New) etkinleştirildi. 15 mekân kişisel anahtarla ad/adres/koordinat olarak yeniden doğrulandı.
- Gerçek Google matrisi 15×15, köşegeni sıfır, bütün mesafeleri sonlu ve negatif olmayan değerlerdir. 105 durak çiftinin iki yönü farklıdır. Köşegen dışı aralık 14–11.251 metredir; Place ID'ler araç yoluna oturtulduğundan iki farklı mekân aynı yol erişimine çok yakın olabilir.
- Varsayılan canlı ACO: 15 benzersiz durak, 14 bacak, matris toplamı **19.702 metre**. Google çok duraklı güzergâhı: **24.610 metre**, **5.895 saniye** (ekranda 1 sa 38 dk), geçerli yol çizgisinde 472 nokta. İki toplam ayrı metriklerde gösterilir.
- Bacaklar karşılaştırıldı: bazı çok duraklı Google bacakları bağımsız matris bacaklarından uzundur. ACO'nun amaç fonksiyonu matris toplamıdır; bütün güzergâhın toplamında küresel optimum iddia edilmez.
- Uygulama yerelde `http://localhost:8501` adresinde başlatıldı.

## Dokümana göre kalan koşullar

| Gereksinim | Durum |
| --- | --- |
| Öğrenci numarasına uygun senaryo | 2312721056 → Senaryo 6; 15 İstanbul tarihî mekânı |
| Python ACO ve beş ayarlanabilir parametre | Hazır ve test edildi |
| Streamlit rota sırası ve yakınsama grafiği | Hazır; örnek veride tarayıcıdan doğrulandı |
| Gerçek koordinat/adresler | 15 mekân standart Google Cloud anahtarıyla yeniden doğrulandı |
| Gerçek 15×15 araç yolu matrisi | Alındı, doğrulandı, yerel önbelleğe kaydedildi |
| Gerçek yol çizgisi, toplam ve süreyle canlı uçtan uca kontrol | Chrome'da gerçek verilerle çalıştı; otomatik arayüz testleri de geçti |
| Notebook | İlk Markdown hücresinde kimlik/depo bilgileri var; gerçek Google yanıtını doğrulayan sayısal kanıtlar, tam matris, bacak karşılaştırması ve dört gömülü tarayıcı görüntüsü eklendi |
| Gizli dosyaların korunması | `.env`, `.streamlit/secrets.toml`, `figure/`, `.cache/` ve test çıktıları `.gitignore` içinde |
| GitHub teslimi | Kullanıcının 4 Aralık 2026 tarihli isteğiyle notebook kanıtları ve uygulama değişiklikleri `MetinTurk/YapayZekaKarinca` deposunun `main` dalına teslim edilir |

Senaryo 6'da dönüş zorunluluğu açıkça belirtilmediği için projedeki mevcut açık rota kararı korundu. Başlangıç ve bitişi ACO seçer. Bir günlük ziyaret kapasitesi, açılış saatleri ve mekânlarda kalma süreleri modelde yer almıyor; gösterilen süre yalnızca araç sürüşüdür.
