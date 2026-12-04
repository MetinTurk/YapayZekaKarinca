# İstanbul Tarihî Mekânlar İçin Rota Optimizasyonu PRD

## Amaç

Bir tur şirketinin İstanbul’da 15 tarihî mekânı araçla hangi sırayla gezdireceğini belirleyen bir Streamlit uygulaması geliştirilecek. Uygulama Google Maps yol mesafelerini ve Python ile geliştirilen Karınca Kolonisi Optimizasyonu (ACO) algoritmasını kullanarak toplam sürüş mesafesini azaltmayı hedefler. Proje, 2312721056 numaralı öğrencinin ödevindeki Senaryo 6’yı karşılar.

## Onaylanan proje kararları

| Konu | Karar |
| --- | --- |
| Coğrafi kapsam | Tarihî Yarımada, Fatih ve çevresi |
| Rota tipi | Açık rota. Gezi son tarihî mekânda biter. |
| Başlangıç ve bitiş | ACO ziyaret sırasını ilk ve son durak dahil belirler. |
| Optimizasyon ölçütü | 15 durak arasındaki 14 sürüş bacağının toplam yol mesafesi |
| Süre kapsamı | Uygulama tahmini araç sürüş süresini gösterir. Ziyaret, yürüme ve bekleme süreleri hesap kapsamı dışındadır. |
| Harita | OpenStreetMap karoları üzerinde (folium/Leaflet). Güzergâh çizgisi ve duraklar Google verisinden çizilir. Google Maps Embed API kullanılmaz. |
| Google API erişimi | Canlı uygulama standart anahtarla tek bir Compute Route Matrix isteği kullanır. Demo anahtarla yapılan API denemelerinde yönlü mesafeler ayrı Compute Routes istekleriyle ölçülür. |

## Durak listesi

Onaylanan 15 durak aşağıda bölgeye göre gruplandırılmıştır. Ziyaret sırasını ACO belirleyecek. Google Maps koordinatları ve araç varış noktaları veri hazırlığı aşamasında doğrulanacak.

| Bölge | Onaylanan duraklar | Kaynak |
| --- | --- | --- |
| Yedikule ve Edirnekapı | Yedikule Hisarı, Kariye Camii, Tekfur Sarayı | [Fatih Belediyesi tarihî eserler listesi](https://www.fatih.bel.tr/tr/main/pages/bugunku-fatih/45) |
| Fatih, Zeyrek ve Süleymaniye | Fatih Camii, Zeyrek Camii, Bozdoğan Kemeri, Süleymaniye Camii | [Fatih Belediyesi tarihî eserler listesi](https://www.fatih.bel.tr/tr/main/pages/bugunku-fatih/45) |
| Beyazıt ve Eminönü | Kapalıçarşı, Mısır Çarşısı | [İstanbul İl Kültür ve Turizm Müdürlüğü çarşılar rehberi](https://istanbul.ktb.gov.tr/TR-276803/carsilar-bedestenler.html) |
| Sultanahmet ve çevresi | Topkapı Sarayı, Ayasofya, Yerebatan Sarnıcı, Sultanahmet Camii, Küçük Ayasofya Camii, Şerefiye Sarnıcı | [Fatih Belediyesi tarihî eserler listesi](https://www.fatih.bel.tr/tr/main/pages/bugunku-fatih/45), [İstanbul İl Kültür ve Turizm Müdürlüğü sarnıçlar rehberi](https://istanbul.ktb.gov.tr/TR-276812/sarniclar-kemerler.html) |

## Kullanıcı akışı

1. Kullanıcı Streamlit ekranında 15 tarihî mekânı görür.
2. Alpha, beta, feromon buharlaşma oranı, karınca sayısı ve iterasyon sayısını ayarlayıp hesaplamayı başlatır.
3. Uygulama doğrulanmış Google Maps verileriyle oluşturulan yönlü mesafe matrisini ACO’ya verir.
4. Kullanıcı bulunan en iyi rotanın durak sırasını, kilometre cinsinden toplam mesafesini, tahmini sürüş süresini, haritasını ve iterasyon grafiğini görür.

## İşlevsel gereksinimler

| Alan | Gereksinim |
| --- | --- |
| Mekân verisi | Google Maps üzerinden her mekânın adı, adresi ve koordinatı doğrulanır. Sürüş hedefleri seçilen mekânlarla eşleştirilir. |
| Mesafe matrisi | Matris 15 çıkış ve 15 varış içerir. Köşegen değeri sıfırdır. A → B ile B → A yol mesafeleri ayrı tutulur. Hesaplamada araç yol mesafesi kullanılır. |
| ACO | Her karınca bir başlangıçtan hareket eder, 15 durağın her birini bir kez ziyaret eder ve son durakta durur. Aday geçişlerin seçiminde feromon ve mesafe birlikte kullanılır. Her iterasyonda feromon güncellenir ve o ana kadarki en iyi mesafe kaydedilir. |
| Sonuç | Haritadaki rota, uygulamada listelenen durak sırasını izler. Grafik, yatay eksende iterasyonu ve dikey eksende o ana kadarki en iyi mesafeyi gösterir. Süre, tahmini sürüş süresi olarak etiketlenir. |
| Hata durumu | Eksik veya hatalı API yapılandırması ile geçerli bir rota hesaplanmasını engelleyen veri sorunları kullanıcıya anlaşılır bir mesajla gösterilir. |
| Anahtar yönetimi | Öğrenci kendi Google Maps API anahtarını kullanır. Gerçek anahtar yerel ortamda korunur. `.env`, `.streamlit/secrets.toml` ve `figure/` GitHub teslimi için `.gitignore` listesine eklenir. |

## Kabul ölçütleri

- Uygulama için 15 doğrulanmış tarihî mekân ve bu mekânlara ait yönlü araç mesafe matrisi vardır.
- Dönen rotanın 15 benzersiz durağı ve 14 bacağı vardır. Bildirilen optimizasyon mesafesi, matris üzerindeki bu bacakların toplamına eşittir.
- Beş ACO parametresi arayüzden değiştirilebilir. Algoritma, optimum değeri bilinen küçük bir örnekle kontrol edilebilir.
- Harita ve sıralı durak listesi aynı güzergâhı gösterir. Yakınsama grafiğindeki en iyi mesafe iterasyon ilerledikçe sabit kalır veya azalır.
- GitHub deposunda kurulum ve kullanım adımlarını içeren `README.md` ve ödeve ait özgün `.ipynb` bulunur. Notebook’un ilk Markdown hücresi ad, soyad, okul numarası ve GitHub depo bağlantısını içerir.

## Değerlendirme

| Ölçüt | Puan |
| --- | ---: |
| Veri hazırlığı ve Google Maps API kullanımı | 20 |
| Python ile ACO geliştirme | 40 |
| Streamlit arayüzü | 25 |
| GitHub teslimi ve dokümantasyon | 15 |

Gereksinimler `kko.docx` belgesindeki Senaryo 6, örnek ödev, teslim koşulları ve değerlendirme tablosuna dayanır.
