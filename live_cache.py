"""Google'dan alınan canlı verinin yerel önbelleği.

Neden var? Google Routes kotası günlük 250 eleman ile sınırlı ve tek 15x15 matris 225 eleman
tutuyor. Sayfa yenilense ya da sunucu yeniden başlasa bile aynı matrisi tekrar istemek kotayı
doldurur. Bu yüzden ilk başarılı yanıt `.cache/google_live.json` dosyasına yazılır.

Dosya yalnızca bu bilgisayarda durur (`.gitignore` içindedir), GitHub'a gönderilmez. Anahtar
önbelleğe yazılmaz. Durak listesi (Place ID sırası) değişirse önbellek geçersiz sayılır.
"""
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from google_maps import DrivingRoute, build_distance_matrix, fetch_matrix_elements

CACHE_PATH = Path(__file__).parent / ".cache" / "google_live.json"


def _route_key(place_ids: list[str]) -> str:
    """Rota sırası önbellekte anahtar olarak kullanılır (sıra değişirse başka rotadır)."""
    return ",".join(place_ids)


def load(place_ids: list[str]) -> dict:
    """Önbelleği okur. Dosya yoksa, bozuksa veya duraklar değişmişse boş sözlük döner."""
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("place_ids") != place_ids:
        return {}
    return data


def save(place_ids: list[str], **updates) -> dict:
    """Önbelleğe `places`, `matrix` veya `routes` alanlarından birini ekleyip dosyaya yazar."""
    data = load(place_ids) or {"place_ids": place_ids}
    data.update(updates)
    data["saved_at"] = datetime.now().strftime("%d.%m.%Y %H:%M")
    CACHE_PATH.parent.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def ensure_matrix(place_ids: list[str], api_key: str) -> list[list[int]]:
    """Mesafe matrisini döndürür. Önbellekte yoksa Google'dan alır ve diske yazar.

    Ham Google yanıtı doğrulanmadan ÖNCE kaydedilir: bir çift için rota bulunamazsa bile günlük
    kotayı harcayan istek boşa gitmez, yanıt incelenebilir ve yeniden istek gerekmez.
    """
    data = load(place_ids)
    if "matrix" in data:
        return data["matrix"]
    if "matrix_elements" not in data:
        data = save(place_ids, matrix_elements=fetch_matrix_elements(place_ids, api_key))
    matrix = build_distance_matrix(place_ids, data["matrix_elements"])
    save(place_ids, matrix=matrix)
    return matrix


def get_route(data: dict, order: list[str]) -> DrivingRoute | None:
    """Verilen durak sırası için daha önce alınmış sürüş güzergâhı varsa döndürür."""
    saved = data.get("routes", {}).get(_route_key(order))
    if not saved:
        return None
    saved["leg_distances"] = tuple(saved["leg_distances"])
    return DrivingRoute(**saved)


def save_route(place_ids: list[str], order: list[str], route: DrivingRoute) -> None:
    """Bir durak sırasının sürüş güzergâhını önbelleğe ekler."""
    routes = load(place_ids).get("routes", {})
    routes[_route_key(order)] = asdict(route)
    save(place_ids, routes=routes)


def clear() -> None:
    """Önbelleği siler (Google'dan yeniden çekmek için)."""
    CACHE_PATH.unlink(missing_ok=True)
