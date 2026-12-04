"""Karınca Kolonisi Optimizasyonu (ACO) ile açık rota bulma.

Problem: N durak ve her durak çiftinin yönlü yol mesafesi (metre) verilir. Karıncalar her
durağa tam bir kez uğrayan en kısa yolu arar. Rota açıktır: başlangıç noktası sabit değildir
ve son duraktan başa dönüş mesafesi eklenmez.

Temel fikir:
  * Her yönlü bağlantının (i -> j) bir feromon değeri (tau) vardır.
  * Karınca i durağındayken j'yi seçme ağırlığı:  tau[i][j]^alpha * (1 / mesafe[i][j])^beta
    - alpha büyürse karıncalar önceki iyi rotaların izini daha çok izler.
    - beta büyürse karıncalar yakın duraklara daha çok yönelir.
  * Her iterasyonun sonunda feromonun bir kısmı buharlaşır, kısa rota bulan karıncalar
    geçtikleri bağlantılara 1 / rota_uzunluğu kadar feromon bırakır.
"""
from collections.abc import Sequence
from dataclasses import dataclass
from math import exp, isfinite, log
from numbers import Real
from random import Random

# Mesafesi 0 olan iki durak (aynı yol noktasına düşenler) için 1/0 hatasını önleyen alt sınır.
MIN_DISTANCE = 1.0
# Feromonun sıfıra inip bir bağlantıyı sonsuza kadar kapatmasını önleyen alt sınır.
MIN_PHEROMONE = 1e-12


@dataclass(frozen=True)
class ACOParameters:
    """Arayüzden değiştirilebilen algoritma ayarları."""

    alpha: float = 1.0        # feromon izinin etkisi
    beta: float = 2.0         # mesafenin (yakınlığın) etkisi
    evaporation: float = 0.2  # her iterasyonda feromonun buharlaşan oranı (0-1 arası)
    ants: int = 30            # her iterasyondaki karınca sayısı
    iterations: int = 100     # toplam iterasyon sayısı
    seed: int = 42            # aynı sonucu tekrar üretebilmek için rastgelelik tohumu


@dataclass(frozen=True)
class ACOResult:
    route: tuple[int, ...]                  # bulunan en iyi durak sırası (durak indeksleri)
    distance_meters: float                  # bu rotanın toplam uzunluğu
    best_by_iteration: tuple[float, ...]    # her iterasyon sonunda "şu ana kadarki en iyi" mesafe


def route_distance(route: Sequence[int], distances: Sequence[Sequence[float]]) -> float:
    """Rotadaki ardışık duraklar arasındaki yönlü mesafelerin toplamı (dönüş bacağı yok)."""
    return sum(distances[origin][destination] for origin, destination in zip(route, route[1:]))


def validate_distances(distances: Sequence[Sequence[float]]) -> None:
    """Hatalı girdilerde algoritmayı başlatmadan anlaşılır bir hata verir."""
    if not isinstance(distances, Sequence) or isinstance(distances, (str, bytes)):
        raise ValueError("Mesafe matrisi sayısal satırlardan oluşmalı.")
    size = len(distances)
    if size < 2 or any(not isinstance(row, Sequence) or isinstance(row, (str, bytes)) or len(row) != size for row in distances):
        raise ValueError("Mesafe matrisi en az iki durağı olan kare bir matris olmalı.")
    if any(isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or value < 0 for row in distances for value in row):
        raise ValueError("Mesafeler sonlu ve negatif olmayan değerler olmalı.")
    if any(distances[index][index] != 0 for index in range(size)):
        raise ValueError("Mesafe matrisinin köşegeni sıfır olmalı.")
    if not isfinite(sum(sum(row) for row in distances)):
        raise ValueError("Mesafelerin toplamı hesaplanabilir sınırı aşıyor.")


def _validate(distances: Sequence[Sequence[float]], p: ACOParameters) -> None:
    validate_distances(distances)
    if any(isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or value < 0 for value in (p.alpha, p.beta)):
        raise ValueError("Alpha ve beta sonlu ve negatif olmayan değerler olmalı.")
    if isinstance(p.evaporation, bool) or not isinstance(p.evaporation, Real) or not isfinite(p.evaporation) or not 0 < p.evaporation < 1:
        raise ValueError("Buharlaşma sonlu ve 0 ile 1 arasında olmalı.")
    if any(type(value) is not int or value < 1 for value in (p.ants, p.iterations)):
        raise ValueError("Buharlaşma 0 ile 1 arasında, karınca ve iterasyon sayıları pozitif olmalı.")
    if type(p.seed) is not int:
        raise ValueError("Rastgelelik tohumu tam sayı olmalı.")


def optimize_open_route(
    distances: Sequence[Sequence[float]], parameters: ACOParameters = ACOParameters()
) -> ACOResult:
    """distances[i][j]: i duraktan j durağa yol mesafesi (metre). En iyi açık rotayı döndürür."""
    _validate(distances, parameters)
    p = parameters
    size = len(distances)
    stops = range(size)
    random = Random(p.seed)

    # 1) Başlangıç değerleri ---------------------------------------------------------------
    # Başlangıç feromonu, ortalama bir rotanın uzunluğunun tersi kadar küçük ve eşit bir değerdir.
    average_leg = sum(sum(row) for row in distances) / (size * (size - 1))
    pheromone = [[1 / max(average_leg * size, MIN_DISTANCE)] * size for _ in stops]
    # Görünürlük (yakınlık) = 1 / mesafe. Mesafeler değişmediği için bir kez hesaplanır.
    closeness = [[1 / max(distance, MIN_DISTANCE) for distance in row] for row in distances]
    # Logaritmik ağırlıkları en büyüğe göre ölçeklemek aynı olasılıkları korur;
    # büyük alpha/beta değerlerinin taşmasını veya tüm ağırlıkları sıfırlamasını önler.
    exponent_scale = max(p.alpha, p.beta, 1.0)

    best_route: tuple[int, ...] = ()
    best_distance = float("inf")
    history = []

    for _ in range(p.iterations):
        deposits = [[0.0] * size for _ in stops]  # bu iterasyonda karıncaların bıraktığı feromon

        # 2) Her karınca bir rota kurar ----------------------------------------------------
        for _ in range(p.ants):
            current = random.choice(stops)  # açık rota: karınca herhangi bir duraktan başlar
            route = [current]
            unvisited = [stop for stop in stops if stop != current]

            while unvisited:
                # Gidilebilecek her durağın ağırlığı: feromon^alpha * yakınlık^beta
                scores = [
                    (p.alpha / exponent_scale) * log(pheromone[current][target])
                    + (p.beta / exponent_scale) * log(closeness[current][target])
                    for target in unvisited
                ]
                highest = max(scores)
                weights = [exp((score - highest) * exponent_scale) for score in scores]
                target = random.choices(unvisited, weights)[0]
                route.append(target)
                unvisited.remove(target)
                current = target

            # 3) Rotayı değerlendir ve en iyiyi sakla -------------------------------------
            distance = route_distance(route, distances)
            if distance < best_distance:
                best_route, best_distance = tuple(route), distance

            # Kısa rota daha çok feromon bırakır (1 / uzunluk). Sadece geçilen yönlü bağlantılara yazılır.
            deposit = 1 / max(distance, MIN_DISTANCE)
            for origin, destination in zip(route, route[1:]):
                deposits[origin][destination] += deposit

        # 4) Feromon güncelleme: buharlaşma + yeni bırakılanlar ------------------------------
        for origin in stops:
            for destination in stops:
                remaining = pheromone[origin][destination] * (1 - p.evaporation)
                pheromone[origin][destination] = max(MIN_PHEROMONE, remaining + deposits[origin][destination])

        history.append(best_distance)  # yakınsama grafiği için

    return ACOResult(best_route, best_distance, tuple(history))
