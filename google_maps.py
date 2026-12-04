"""Google Maps Platform istekleri: adres/mekân arama, koordinat, yol mesafesi matrisi ve rota.

Tüm istekler standart kütüphane (urllib) ile REST olarak yapılır. API anahtarı koda yazılmaz;
`.env` dosyasından veya ortam değişkeninden okunur.
"""
import argparse
import json
import os
import sys
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from getpass import GetPassWarning, getpass
from pathlib import Path
from math import isfinite
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from aco import validate_distances


YEDIKULE_ADDRESS = "Yedikule Meydanı Sokak No:9, Fatih, İstanbul, Türkiye"


@dataclass(frozen=True)
class DrivingRoute:
    distance_meters: int
    duration_seconds: int
    leg_distances: tuple[int, ...]
    polyline: str = ""  # Google'ın kodlanmış yol çizgisi. decode_polyline ile çözülür.

    def __post_init__(self):
        values = (self.distance_meters, self.duration_seconds, *self.leg_distances)
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Google güzergâh mesafesi ve süresi negatif olmayan tam sayılar olmalı.")
        # Her bacak metreye yuvarlanabildiğinden küçük toplam farklarına izin ver.
        if not self.leg_distances or abs(sum(self.leg_distances) - self.distance_meters) > len(self.leg_distances):
            raise ValueError("Google güzergâhının toplam mesafesi bacaklarıyla uyuşmuyor.")
        if not isinstance(self.polyline, str):
            raise ValueError("Google güzergâh çizgisi metin olmalı.")
        if self.polyline and len(decode_polyline(self.polyline)) < 2:
            raise ValueError("Google güzergâh çizgisinde yeterli nokta yok.")


def decode_polyline(encoded: str) -> list[tuple[float, float]]:
    """Google'ın "encoded polyline" biçimini (enlem, boylam) çiftlerine çevirir."""
    if not isinstance(encoded, str):
        raise ValueError("Google yol çizgisi metin olmalı.")
    points, index, lat, lng = [], 0, 0, 0
    while index < len(encoded):
        for axis in (0, 1):  # önce enlem, sonra boylam farkı okunur
            shift = result = 0
            while True:
                if index >= len(encoded) or shift > 30:
                    raise ValueError("Google yol çizgisi eksik veya bozuk.")
                byte = ord(encoded[index]) - 63
                if not 0 <= byte <= 63:
                    raise ValueError("Google yol çizgisinde geçersiz karakter var.")
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if axis == 0:
                lat += delta
            else:
                lng += delta
        point = (lat / 1e5, lng / 1e5)
        if not -90 <= point[0] <= 90 or not -180 <= point[1] <= 180:
            raise ValueError("Google yol çizgisinde geçersiz koordinat var.")
        points.append(point)
    return points


def validate_places(places: list[dict], size: int) -> None:
    """Eksik konumların harita çizilirken uygulamayı çökertmesini önler."""
    if not isinstance(places, list) or len(places) != size:
        raise ValueError("Her durak için Google konum verisi gerekli.")
    for place in places:
        if not isinstance(place, dict) or not isinstance(place.get("location"), dict):
            raise ValueError("Google yanıtında mekân koordinatları eksik.")
        point = place["location"]
        for name, limit in (("latitude", 90), ("longitude", 180)):
            value = point.get(name)
            if type(value) not in (float, int) or not isfinite(value) or not -limit <= value <= limit:
                raise ValueError("Google yanıtında geçersiz mekân koordinatı var.")
        if not isinstance(place.get("formattedAddress"), str) or not place["formattedAddress"].strip():
            raise ValueError("Google yanıtında mekân adresi eksik.")


def _routes_from_response(payload: dict) -> list[dict]:
    if not isinstance(payload, dict) or not isinstance(payload.get("routes", []), list):
        raise ValueError("Google sürüş güzergâhı yanıtının biçimi geçersiz.")
    routes = payload.get("routes", [])
    if any(not isinstance(route, dict) for route in routes):
        raise ValueError("Google sürüş güzergâhı yanıtının biçimi geçersiz.")
    return routes


def read_api_key(*key_names: str) -> str:
    """API anahtarını okur. Önce ortam değişkenlerine, sonra yerel .env dosyasına bakar.

    Aynı anda birden çok ad varsa `key_names` sırası öncelik belirler (dosyadaki satır sırası değil)
    ve boş değerler atlanır. Böylece `.env.example`'dan kalan boş bir satır gerçek anahtarı gölgelemez.
    """
    key_names = key_names or ("GOOGLE_MAPS_API_KEY", "api_key")
    for name in key_names:
        if value := os.environ.get(name, "").strip():
            return value
    values = dict.fromkeys(key_names, "")

    path = Path(__file__).with_name(".env")
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, separator, value = line.partition("=")
            name = name.strip()
            if separator and name in values and not values[name]:
                values[name] = value.strip().strip("\"'")
    return next((values[name] for name in key_names if values[name]), "")


def geocode_address(address: str, api_key: str) -> list[dict]:
    """Açık adresi Geocoding API ile koordinata çevirir."""
    encoded_address = quote(address, safe="")
    url = f"https://geocode.googleapis.com/v4/geocode/address/{encoded_address}"
    request = Request(
        f"{url}?regionCode=TR&languageCode=tr",
        headers={
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": (
                "results.formattedAddress,results.location,"
                "results.placeId,results.granularity"
            ),
        },
    )
    with urlopen(request, timeout=15) as response:
        return json.load(response).get("results", [])


def search_places(query: str, api_key: str) -> list[dict]:
    """Mekân adını Places API (New) ile arar; ad, adres, koordinat ve Place ID döndürür."""
    body = json.dumps({
        "textQuery": query,
        "languageCode": "tr",
        "regionCode": "TR",
        "pageSize": 3,
    }).encode("utf-8")
    request = Request(
        "https://places.googleapis.com/v1/places:searchText",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,places.location",
        },
    )
    with urlopen(request, timeout=15) as response:
        return json.load(response).get("places", [])


def fetch_matrix_elements(place_ids: list[str], api_key: str) -> list[dict]:
    """Routes API'ye tüm durak çiftleri için tek istek gönderir ve ham eleman listesini döndürür.

    Günlük kota tek matrise yettiği için ham yanıt, doğrulanmadan önce önbelleğe yazılabilsin diye
    ayrı bir adımdır (bkz. live_cache.ensure_matrix).
    """
    waypoints = [{"waypoint": {"placeId": place_id}} for place_id in place_ids]
    body = json.dumps({
        "origins": waypoints,
        "destinations": waypoints,
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_UNAWARE",
    }).encode("utf-8")
    request = Request(
        "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": "originIndex,destinationIndex,status,condition,distanceMeters",
        },
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def build_distance_matrix(place_ids: list[str], elements: list[dict]) -> list[list[int]]:
    """Ham Routes yanıtından kare mesafe matrisi kurar (satır = çıkış, sütun = varış, metre).

    Yol tek yönlü olabildiği için A->B ile B->A farklı olabilir. Herhangi bir çift için rota
    bulunamadıysa ValueError verir.
    """
    if len(place_ids) < 2 or len(set(place_ids)) != len(place_ids):
        raise ValueError("Matris için en az iki farklı Place ID gerekli.")
    if not isinstance(elements, list):
        raise ValueError("Google mesafe matrisi yanıtı bir eleman listesi olmalı.")
    indices = range(len(place_ids))
    distances = {(index, index): 0 for index in indices}
    seen = set()
    for element in elements:
        if not isinstance(element, dict) or not isinstance(element.get("status", {}), dict):
            raise ValueError("Google mesafe matrisi elemanı bozuk.")
        # Protobuf JSON sıfır değerli indeksleri atlayabilir.
        origin = element.get("originIndex", 0)
        destination = element.get("destinationIndex", 0)
        if any(type(index) is not int or index not in indices for index in (origin, destination)):
            raise ValueError("Google mesafe matrisinde geçersiz durak indeksi var.")
        if (origin, destination) in seen:
            raise ValueError("Google mesafe matrisinde tekrarlanan bağlantı var.")
        seen.add((origin, destination))
        if element.get("condition") == "ROUTE_EXISTS" and not element.get("status", {}).get("code", 0):
            if origin != destination:
                distance = element.get("distanceMeters", 0)
                if type(distance) is not int or distance < 0:
                    raise ValueError("Google mesafe matrisinde geçersiz yol mesafesi var.")
                distances[origin, destination] = distance

    missing = [(i + 1, j + 1) for i in indices for j in indices if (i, j) not in distances]
    if missing:
        first_origin, first_destination = missing[0]
        raise ValueError(f"{len(missing)} bağlantı için sürüş mesafesi alınamadı. İlk bağlantı {first_origin} → {first_destination}.")

    matrix = [[distances[i, j] for j in indices] for i in indices]
    validate_distances(matrix)
    return matrix


def compute_distance_matrix(place_ids: list[str], api_key: str) -> list[list[int]]:
    """Routes API ile tüm durak çiftleri için araç yolu mesafesini (metre) tek istekte alır."""
    return build_distance_matrix(place_ids, fetch_matrix_elements(place_ids, api_key))


def compute_driving_distance(origin_id: str, destination_id: str, api_key: str) -> int:
    """İki durak arasındaki tek yönlü araç yolu mesafesi (demo anahtarıyla ikili sorgu için)."""
    body = json.dumps({
        "origin": {"placeId": origin_id},
        "destination": {"placeId": destination_id},
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_UNAWARE",
    }).encode("utf-8")
    request = Request(
        "https://routes.googleapis.com/directions/v2:computeRoutes",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": "routes.distanceMeters",
        },
    )
    with urlopen(request, timeout=15) as response:
        routes = _routes_from_response(json.load(response))
    if not routes:
        raise ValueError(f"{origin_id} → {destination_id} için araç yolu bulunamadı.")
    distance = routes[0].get("distanceMeters", 0)
    if type(distance) is not int or distance < 0:
        raise ValueError("Google sürüş mesafesi geçersiz.")
    return distance


def iter_demo_distance_rows(place_ids: list[str], api_key: str) -> Iterator[list[int]]:
    """Matris satırlarını ikili sorgularla tek tek üretir."""
    for origin in place_ids:
        yield [
            0 if origin == destination else compute_driving_distance(origin, destination, api_key)
            for destination in place_ids
        ]


def compute_ordered_route(place_ids: list[str], api_key: str) -> DrivingRoute:
    """Durakları verilen sırayla gezen sürüş güzergâhını (mesafe, süre, bacaklar, çizgi) alır."""
    if not 2 <= len(place_ids) <= 27 or len(set(place_ids)) != len(place_ids):
        raise ValueError("Sürüş güzergâhı için 2–27 farklı durak gerekli.")
    waypoints = [{"placeId": place_id} for place_id in place_ids]
    body = json.dumps({
        "origin": waypoints[0],
        "destination": waypoints[-1],
        "intermediates": waypoints[1:-1],
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_UNAWARE",
        "optimizeWaypointOrder": False,
    }).encode("utf-8")
    request = Request(
        "https://routes.googleapis.com/directions/v2:computeRoutes",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": (
                "routes.distanceMeters,routes.duration,routes.legs.distanceMeters,"
                "routes.polyline.encodedPolyline"
            ),
        },
    )
    with urlopen(request, timeout=25) as response:
        routes = _routes_from_response(json.load(response))
    if not routes or not isinstance(routes[0].get("legs"), list) or len(routes[0]["legs"]) != len(place_ids) - 1:
        raise ValueError("Google, seçilen durak sırasının tamamı için sürüş güzergâhı döndürmedi.")

    route = routes[0]
    if any(not isinstance(leg, dict) for leg in route["legs"]) or not isinstance(route.get("polyline", {}), dict):
        raise ValueError("Google güzergâhının bacakları veya yol çizgisi geçersiz.")
    duration = route["duration"]
    if not isinstance(duration, str) or not duration.endswith("s"):
        raise ValueError("Google güzergâh süresi geçersiz.")
    seconds = float(duration[:-1])
    if not isfinite(seconds) or seconds < 0:
        raise ValueError("Google güzergâh süresi geçersiz.")
    return DrivingRoute(
        route["distanceMeters"],
        round(seconds),
        tuple(leg.get("distanceMeters", 0) for leg in route["legs"]),
        route.get("polyline", {}).get("encodedPolyline", ""),
    )


def fetch_place_location(place_id: str, api_key: str) -> dict:
    """Place ID ile mekânın adresini ve koordinatını (location.latitude/longitude) alır."""
    request = Request(
        f"https://places.googleapis.com/v1/places/{quote(place_id, safe='')}?languageCode=tr&regionCode=TR",
        headers={"X-Goog-Api-Key": api_key, "X-Goog-FieldMask": "displayName,formattedAddress,location"},
    )
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def main() -> None:
    """Komut satırı aracı: adres, mekân veya mesafe matrisi sorgular."""
    parser = argparse.ArgumentParser(description="Google Maps ile bir adresi veya mekânı sorgula.")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("address", nargs="?", default=YEDIKULE_ADDRESS, help="Sorgulanacak açık adres")
    target.add_argument("--place", metavar="MEKÂN", help="Mekân adı ve konumu")
    target.add_argument("--matrix", action="store_true", help="Onaylanan durakların sürüş mesafesi matrisi")
    target.add_argument("--demo-matrix", action="store_true", help="Her yönü ayrı Compute Routes isteğiyle ölç")
    args = parser.parse_args()
    if args.place is None:
        query = args.address.strip()
        lookup = geocode_address
    else:
        query = args.place.strip()
        lookup = search_places
    if not query:
        parser.error("Arama metni boş bırakılamaz.")

    api_key = read_api_key()
    if not api_key:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                api_key = getpass("Maps Demo Key (giriş gizli): ").strip()
        except (GetPassWarning, EOFError):
            sys.exit("Anahtarı girmek için etkileşimli bir terminal aç.")
    if not api_key:
        sys.exit("Maps Demo Key boş bırakıldı.")

    try:
        if args.matrix or args.demo_matrix:
            path = Path(__file__).with_name("locations.json")
            locations = json.loads(path.read_text(encoding="utf-8"))
            place_ids = [location["place_id"] for location in locations]
            if args.demo_matrix:
                distances = list(iter_demo_distance_rows(place_ids, api_key))
            else:
                distances = compute_distance_matrix(place_ids, api_key)
            results = {
                "stops": [location["name"] for location in locations],
                "distance_meters": distances,
            }
        else:
            results = lookup(query, api_key)
    except HTTPError as error:
        if args.matrix and error.code == 403:
            sys.exit("Bu anahtar Google Compute Route Matrix erişimine sahip değil (HTTP 403).")
        if args.demo_matrix and error.code == 429:
            sys.exit("Google Maps Demo Key kotasına ulaşıldı (HTTP 429).")
        sys.exit(f"Google Maps API HTTP {error.code} yanıtı verdi.")
    except (URLError, TimeoutError):
        sys.exit("Google Maps API bağlantısı kurulamadı.")
    except json.JSONDecodeError:
        sys.exit("Google Maps API okunabilir bir JSON yanıtı vermedi.")
    except ValueError as error:
        sys.exit(str(error))

    if not results:
        sys.exit(f"Bu sorgu için sonuç bulunamadı: {query}")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
