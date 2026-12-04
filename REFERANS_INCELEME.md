# Referans depo ve Google Cloud veri alma

İnceleme: 4 Aralık 2026. Referans: [Taha160/karincakolonisi](https://github.com/Taha160/karincakolonisi).

## Depo karşılaştırması

README, `main.py`, `config.py`, `core/ant_algorithm.py`, `core/matrix_utils.py`, `data/coordinates.py`, `visual/plotting.py` ve `tests/test_project.py` okundu. Referans kod çalıştırılmadı veya projeye kopyalanmadı.

| Konu | Referans depo | Bu proje |
| --- | --- | --- |
| Senaryo | 8, Isparta afet toplanma alanlarına drone | 6, İstanbul'da 15 tarihî mekân turu |
| Koordinat/adres | Google Places metin araması | Onaylanan 15 Place ID ile Google Places ayrıntıları |
| Yol mesafesi | OSRM / OpenStreetMap | Google Routes Compute Route Matrix |
| Ek mesafe modeli | Drone için Haversine kuş uçuşu | Yapay verili, açıkça etiketlenen ayrı gösterim modu |
| Rota | Kullanıcı başlangıcı seçer, başlangıca dönen kapalı tur | ACO başlangıç/bitişi seçer, 14 bacaklı açık rota |
| ACO | Ant System, yönlü feromon, alpha/beta, buharlaşma, Q | Ant System, yönlü feromon, alpha/beta, buharlaşma, sabit Q=1 |
| Sayısal yöntem | Logaritmik seçim ağırlıkları | Aşırı sonlu alpha/beta değerlerini de ölçekleyen logaritmik seçim |
| Harita | Folium; OSRM yol geometrisi | Folium; Google yol geometrisi |
| Veri ve sonuç | Oturum önbelleği, JSON indirme, grafik kaydı | Yerel disk önbelleği, ayrı matris/güzergâh metrikleri, notebook |
| Test | Pytest ve Streamlit AppTest | Unittest ve Streamlit AppTest |

İki proje aynı dersin ACO + Streamlit + harita yaklaşımını kullanıyor, ancak aynı senaryo değil. Referans README'si Google yol mesafesi yerine OSRM kullanıldığını ve bunun yönergeden farklı olduğunu açıkça belirtiyor. Bizim projede Google sürüş mesafesi şartı korunur; OSRM veya kuş uçuşu mesafeler gerçek Google mesafesi olarak sunulmaz.

Referanstan yararlı görülen yöntemler: algoritmayı arayüzden ayrı tutma, yönlü mesafeleri koruma, hata halinde veri uydurmama, küçük örnekte tam tarama ile kontrol, gerçek yol çizgisini durak sırasıyla eşleştirme ve veri kaynağını açıkça belirtme. Mevcut düzeltmeler bu ilkelerle uyumludur.

## Google Cloud üzerinden uygulanan yol

1. Tarayıcıda Google Cloud → Google Maps Platform açıldı, mevcut `Karinca Rota Odevi` (`karinca-rota-odevi`) projesi seçili bulundu.
2. APIs & Services sayfasında **Routes API** etkin bulundu. **Places API (New)** etkinleştirildi ve kartın `Disable` durumuna geçtiği doğrulandı.
3. Faturalandırma ekranında mevcut **Pay as you go** planı görüldü. Plan, ödeme yöntemi veya abonelik değiştirilmedi.
4. Keys & Credentials altında mevcut **Maps Platform API Key** bulundu. Yeni anahtar oluşturulmadı; anahtarın erişim kısıtları değiştirilmedi.
5. Kullanıcı kısa süreli sistem panosu kullanımına açık onay verdi. Mevcut anahtar yalnızca bu projenin `.env` dosyasındaki `GOOGLE_MAPS_API_KEY` değişkenine aktarıldı ve pano temizlendi. Gizli değer rapora, koda veya notebook'a yazılmadı.
6. Streamlit'te **Canlı Google Maps → Rotayı hesapla** ile 225 elemanlı 15×15 matris ve sıralı yol geometrisi/süresi alındı.
7. Places API üzerinden 15 mekânın adı, adresi ve koordinatı standart anahtarla yeniden çekilip doğrulandı; mevcut matris silinmeden yerel önbelleğe eklendi.

Cloud paneli veriyi hesaplayan uygulama değildir: hizmetleri ve erişimi yönetir. Veriyi Python kodundaki Places ve Routes HTTPS istekleri alır. [Google Routes matris belgeleri](https://developers.google.com/maps/documentation/routes/compute_route_matrix), [Places ayrıntı belgeleri](https://developers.google.com/maps/documentation/places/web-service/place-details).

## Gerçek sonuç ve yorum

Varsayılan ACO ayarlarıyla matris toplamı 19,702 km; aynı ziyaret sırası için Google çok duraklı yol hesabı 24,610 km ve 5.895 saniyedir. Uygulama bağımsız bacakları optimize eder. Çok duraklı sürüşün yol bağlantısı tercihleri farklı olabildiğinden iki mesafe ayrı gösterilir; bu fark örnek veriden kaynaklanmaz.

Veri 15 farklı mekân, 14 sürüş bacağı ve yönlü matris kurallarını karşılar. Süre ziyaret, yürüme ve beklemeyi içermez; bütün mekânların bir güne sığacağı iddiası yapılmaz.
