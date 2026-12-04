"""Streamlit arayüzü: İstanbul Tarihî Yarımada için ACO ile açık sürüş rotası.

Veri kaynağı iki modludur:
  * Örnek veri: yapay mesafelerle ACO akışını gösterir, Google anahtarı gerekmez.
  * Canlı Google Maps: koordinatlar Places API'den, yol mesafeleri Routes API'den gelir.
    Gelen veri yerel önbelleğe yazılır (live_cache.py), böylece günlük kota harcanmaz.
Canlı harita OpenStreetMap karoları üzerinde, örnek rota şematik olarak çizilir.
"""
import json
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

import altair as alt
import folium
import streamlit as st

import live_cache
from aco import ACOParameters, ACOResult, optimize_open_route
from demo_data import DEMO_POINTS, demo_distance_matrix
from google_maps import (
    DrivingRoute,
    compute_ordered_route,
    decode_polyline,
    fetch_place_location,
    read_api_key,
    validate_places,
)


ROOT = Path(__file__).parent
LOCATIONS = json.loads((ROOT / "locations.json").read_text(encoding="utf-8"))
PLACE_IDS = [stop["place_id"] for stop in LOCATIONS]
DEMO = "Örnek veri"
LIVE = "Canlı Google Maps"
GOOGLE_ERRORS = (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError, OSError)
GREEN = "#12634F"


@dataclass
class Run:
    """Bir hesaplamanın sonucu ve ekranda gösterilecek her şey."""

    result: ACOResult
    parameters: ACOParameters
    distances: list[list[int]]
    driving_route: DrivingRoute | None = None
    driving_error: str = ""
    places: list[dict] | None = None


def format_km(meters: float) -> str:
    return f"{meters / 1000:.2f}".replace(".", ",") + " km"


def format_duration(seconds: int) -> str:
    hours, remaining = divmod(seconds, 3600)
    minutes = round(remaining / 60)
    if minutes == 60:
        hours, minutes = hours + 1, 0
    return f"{hours} sa {minutes} dk" if hours else f"{minutes} dk"


def google_error(error: Exception) -> str:
    """Google hatalarını kullanıcının anlayacağı Türkçe mesaja çevirir."""
    if isinstance(error, HTTPError):
        if error.code in (401, 403):
            return (
                f"Google erişimi reddetti (HTTP {error.code}). Anahtarın Routes API ve Places API (New) "
                "iznine sahip olduğunu ve proje faturasının bağlı olduğunu kontrol et."
            )
        if error.code == 429:
            return "Google API kotası doldu (HTTP 429). Kota yenilendiğinde tekrar deneyebilirsin."
        return f"Google hizmeti HTTP {error.code} yanıtı verdi."
    if isinstance(error, (URLError, TimeoutError)):
        return "Google’a bağlanılamadı. İnternet bağlantısını kontrol et."
    if isinstance(error, KeyError):
        return "Google yanıtında rota için gerekli alanlar eksik."
    if isinstance(error, TypeError):
        return "Google yanıtının veya önbellekteki verinin biçimi geçersiz. Google verisini yeniden çekmeyi dene."
    if isinstance(error, OSError):
        return "Yerel yapılandırma veya Google önbelleği okunamadı/yazılamadı. Dosya izinlerini ve boş disk alanını kontrol et."
    return str(error)


# --- Grafikler ve harita ------------------------------------------------------------------


def route_schema(route: tuple[int, ...]) -> alt.LayerChart:
    """Örnek veri modunda yapay noktaların şematik rota çizimi (gerçek harita değildir)."""
    points = [
        {"x": DEMO_POINTS[stop][0], "y": DEMO_POINTS[stop][1], "Sıra": step, "Durak": LOCATIONS[stop]["name"]}
        for step, stop in enumerate(route, start=1)
    ]
    chart = alt.Chart(alt.Data(values=points)).encode(
        x=alt.X("x:Q", axis=None, scale=alt.Scale(domain=[0, 9.6])),
        y=alt.Y("y:Q", axis=None, scale=alt.Scale(domain=[0.2, 6.8])),
        tooltip=["Sıra:O", "Durak:N"],
    )
    path = chart.mark_line(color="#729B8E", strokeWidth=2.6).encode(order="Sıra:Q")
    markers = chart.mark_circle(size=590, color=GREEN, opacity=1, stroke="#F5F5EF", strokeWidth=2)
    labels = chart.mark_text(color="white", fontSize=12, fontWeight="bold").encode(text="Sıra:O")
    return (path + markers + labels).properties(height=350).configure_view(stroke=None)


def convergence_chart(run: Run) -> alt.LayerChart:
    """İterasyona göre "şimdiye kadarki en iyi mesafe" çizgisi. Hiç yükselmez, sadece düşer."""
    distances = run.result.best_by_iteration
    data = [{"İterasyon": i, "Mesafe (km)": value / 1000} for i, value in enumerate(distances, start=1)]
    minimum, maximum = min(distances) / 1000, max(distances) / 1000
    margin = max((maximum - minimum) * 0.05, maximum * 0.01, 0.001)
    point = alt.selection_point(nearest=True, on="pointerover", fields=["İterasyon"], empty=False)
    base = alt.Chart(alt.Data(values=data)).encode(
        x=alt.X("İterasyon:Q", axis=alt.Axis(tickMinStep=1), scale=alt.Scale(domain=[1, max(2, len(data))], nice=False)),
        y=alt.Y("Mesafe (km):Q", scale=alt.Scale(domain=[max(0, minimum - margin), maximum + margin], nice=False)),
        tooltip=["İterasyon:Q", alt.Tooltip("Mesafe (km):Q", format=".3f")],
    )
    line = base.mark_line(color=GREEN, strokeWidth=3, interpolate="step-after", point=len(data) == 1)
    targets = base.mark_circle(opacity=0).add_params(point)
    selected = base.mark_circle(color=GREEN, size=65).transform_filter(point)
    return (line + targets + selected).properties(height=235)


def route_map_html(route: tuple[int, ...], places: list[dict], driving: DrivingRoute | None) -> str:
    """Rotayı OpenStreetMap üzerine çizer ve Leaflet haritasının HTML'ini döndürür.

    Çizgi: Google'ın verdiği yol çizgisi varsa o, yoksa durakları sırayla birleştiren düz çizgi.
    Her durak, ziyaret sırasını gösteren numaralı bir daire ile işaretlenir.
    """
    coords = [(p["location"]["latitude"], p["location"]["longitude"]) for p in places]
    stops = [coords[index] for index in route]
    line = decode_polyline(driving.polyline) if driving and driving.polyline else stops

    osm_map = folium.Map(tiles="OpenStreetMap", zoom_control=True)
    road_available = bool(driving and driving.polyline)
    folium.PolyLine(line, color=GREEN, weight=5, opacity=0.85, dash_array=None if road_available else "7, 9").add_to(osm_map)
    for step, (index, point) in enumerate(zip(route, stops), start=1):
        circle = (
            f'<div style="background:{GREEN};color:#fff;border:2px solid #fff;border-radius:50%;'
            "width:26px;height:26px;line-height:22px;text-align:center;font:700 12px sans-serif;"
            f'box-shadow:0 1px 4px rgba(0,0,0,.5)">{step}</div>'
        )
        folium.Marker(
            point,
            tooltip=escape(f"{step}. {LOCATIONS[index]['name']}"),
            icon=folium.DivIcon(html=circle, icon_size=(26, 26), icon_anchor=(13, 13)),
        ).add_to(osm_map)
    osm_map.fit_bounds(line + stops, padding=(24, 24))
    return osm_map.get_root().render()


def directions_links(route: tuple[int, ...]) -> None:
    """Google Maps'te açılan yol tarifi bağlantıları (sıra ACO sonucunu izler)."""
    # Beş durak, Google Maps'in mobil web ortamındaki üç ara durak sınırına sığar.
    with st.expander("Google Maps’te yol tarifini aç"):
        for offset in range(0, len(route) - 1, 4):
            group = [LOCATIONS[index] for index in route[offset:offset + 5]]
            params = {
                "api": 1, "travelmode": "driving",
                "origin": group[0]["name"], "origin_place_id": group[0]["place_id"],
                "destination": group[-1]["name"], "destination_place_id": group[-1]["place_id"],
            }
            if len(group) > 2:
                params["waypoints"] = "|".join(stop["name"] for stop in group[1:-1])
                params["waypoint_place_ids"] = "|".join(stop["place_id"] for stop in group[1:-1])
            st.link_button(f"{offset + 1}–{offset + len(group)}. duraklar", "https://www.google.com/maps/dir/?" + urlencode(params))


# --- Canlı veri ---------------------------------------------------------------------------


def ensure_places(api_key: str) -> list[dict]:
    """15 durağın adres ve koordinatını döndürür. Önbellekte yoksa Google Places'tan alır."""
    data = live_cache.load(PLACE_IDS)
    if "places" not in data:
        with st.spinner("Mekân adresleri ve koordinatları alınıyor…"):
            places = [fetch_place_location(place_id, api_key) for place_id in PLACE_IDS]
            validate_places(places, len(PLACE_IDS))
        data = live_cache.save(PLACE_IDS, places=places)
    return data["places"]


def run_live(parameters: ACOParameters, api_key: str) -> Run:
    """Canlı mod: koordinat ve matrisi önbellekten (yoksa Google'dan) alır, ACO'yu çalıştırır."""
    places = ensure_places(api_key)
    with st.spinner("Google’dan yönlü sürüş mesafeleri alınıyor…"):
        distances = live_cache.ensure_matrix(PLACE_IDS, api_key)
    data = live_cache.load(PLACE_IDS)

    result = optimize_open_route(distances, parameters)
    run = Run(result, parameters, distances, places=places)

    # Bulunan sıra için Google'dan sürüş güzergâhı (süre ve yol çizgisi) alınır.
    route_ids = [PLACE_IDS[index] for index in result.route]
    run.driving_route = live_cache.get_route(data, route_ids)
    if run.driving_route is None and not api_key:
        run.driving_error = "Matris önbellekten hesaplandı. Bu sıranın yol çizgisi ve süresi için Google API anahtarı gerekli."
    elif run.driving_route is None:
        try:
            with st.spinner("Sürüş güzergâhı ve tahmini süre alınıyor…"):
                run.driving_route = compute_ordered_route(route_ids, api_key)
            live_cache.save_route(PLACE_IDS, route_ids, run.driving_route)
        except GOOGLE_ERRORS as error:
            run.driving_error = google_error(error)
    return run


# --- Sayfa bölümleri ----------------------------------------------------------------------


def display_result(run: Run, source: str, places: list[dict] | None) -> None:
    """Metrikler, harita, ziyaret sırası ve yakınsama grafiği."""
    result = run.result
    route = result.route
    driving = run.driving_route
    duration = "Bekliyor"
    if source == DEMO:
        duration = format_duration(round(result.distance_meters / (22_000 / 3600)))
    elif driving:
        duration = format_duration(driving.duration_seconds)

    metrics = st.columns(4 if driving else 3)
    distance, time, stops = metrics[:3]
    distance.metric("Matris toplamı", format_km(result.distance_meters), border=True)
    time.metric("Örnek süre" if source == DEMO else "Tahmini sürüş", duration, border=True)
    stops.metric("Durak sayısı", str(len(route)), border=True)
    if driving:
        metrics[3].metric("Haritadaki güzergâh", format_km(driving.distance_meters), border=True)
        st.caption("ACO matris toplamını azaltır. Sürüş süresi ve haritadaki güzergâh, Google’ın bütün durak sırası için yaptığı ayrı hesaptır.")

    plot, itinerary = st.columns([1.65, 1], gap="large")
    with plot:
        st.subheader("Güzergâh")
        if source == DEMO:
            st.altair_chart(route_schema(route), width="stretch")
            st.caption("Örnek rota şeması · Noktalar ve mesafeler yapaydır.")
        elif places:
            st.iframe(route_map_html(route, places, driving), height=420)
            st.caption("Harita © OpenStreetMap katkıcıları · Duraklar ve yol verisi Google Maps’ten alınmıştır.")
            if not driving or not driving.polyline:
                st.warning("Yol çizgisi alınamadı. Kesikli bağlantılar yalnızca ziyaret sırasını gösterir; araç yolu değildir.")
        else:
            st.info("Haritayı çizmek için 15 durağın koordinatları gerekiyor.")
        if source == LIVE:
            if run.driving_error:
                st.warning(run.driving_error)
            if driving:
                st.caption(f"Google’ın çizdiği güzergâh {format_km(driving.distance_meters)}. Matris toplamı her bacağı bağımsız ölçer.")
            directions_links(route)
    with itinerary:
        st.subheader("Ziyaret sırası")
        rows = []
        for i, stop in enumerate(route):
            leg = "Başlangıç"
            if i:
                meters = run.distances[route[i - 1]][stop]
                leg = format_km(meters)
            rows.append({"Durak": f"{i + 1} · {LOCATIONS[stop]['name']}", "Önceki duraktan": leg})
        st.dataframe(rows, hide_index=True, width="stretch", height=375)

    st.subheader("İterasyonlara göre en iyi mesafe")
    st.altair_chart(convergence_chart(run), width="stretch")
    st.caption(f"{run.parameters.ants} karınca · {run.parameters.iterations} iterasyon · rastgelelik tohumu {run.parameters.seed}")


def display_locations(source: str, api_key: str) -> None:
    """15 durağın listesi. Canlı modda Google'dan alınan adres ve koordinatlar da gösterilir."""
    columns = [{"Durak": stop["name"]} for stop in LOCATIONS]
    if source == LIVE:
        places = live_cache.load(PLACE_IDS).get("places")
        if not places and st.button("15 konumu Google Maps ile doğrula", disabled=not api_key):
            try:
                places = ensure_places(api_key)
            except GOOGLE_ERRORS as error:
                st.error(google_error(error))
        if places:
            for row, place in zip(columns, places):
                if isinstance(place.get("displayName"), dict):
                    row["Google adı"] = place["displayName"].get("text", "—")
                row["Adres"] = place.get("formattedAddress", "—")
                point = place.get("location", {})
                row["Enlem"] = point.get("latitude")
                row["Boylam"] = point.get("longitude")
            st.caption("Konum ve adres verileri Google Maps’ten alınmıştır.")
    st.dataframe(columns, hide_index=True, width="stretch", height=460)


def main() -> None:
    st.set_page_config(page_title="Tarihî Yarımada Rota Planlayıcı", page_icon="🧭", layout="wide")
    st.markdown("""
        <style>
        .stMainBlockContainer {max-width: 1220px; padding-top: 4.5rem;}
        .route-hero {background: #123E34; color: #fff; border-radius: 18px; padding: 1.75rem 2rem;
                     margin-bottom: 1.25rem; border-bottom: 5px solid #BC8540;}
        .route-hero h1 {color: #fff; font-size: clamp(1.8rem, 5vw, 2.8rem); line-height: 1.13; margin: 0; padding: 0;}
        .route-hero p {margin: .75rem 0 0; color: #D5E7DC; line-height: 1.5;}
        @media (max-width: 680px) {.route-hero {padding: 1.4rem;}}
        </style>
        <section class="route-hero">
          <h1>Tarihî Yarımada Rota Planlayıcı</h1>
          <p>İstanbul’da 15 tarihî durak için açık sürüş rotası · Karınca Kolonisi Optimizasyonu</p>
        </section>
    """, unsafe_allow_html=True)

    api_key = read_api_key()
    saved = live_cache.load(PLACE_IDS)
    cached_ready = "matrix" in saved and "places" in saved
    st.session_state.setdefault("runs", {})

    # Kenar çubuğu: veri kaynağı ve ACO parametreleri
    with st.sidebar:
        st.header("Rota ayarları")
        source = st.radio("Veri kaynağı", [DEMO, LIVE])
        if source == LIVE and not api_key and not cached_ready:
            st.warning("Canlı kullanım için yerel `.env` dosyasına Google Maps API anahtarı ekle.")
        with st.form("aco_parameters"):
            parameters = ACOParameters(
                alpha=st.slider("Alpha · Feromon etkisi", 0.0, 5.0, 1.0, 0.1),
                beta=st.slider("Beta · Mesafe etkisi", 0.0, 8.0, 2.0, 0.1),
                evaporation=st.slider("Feromon buharlaşması", 0.05, 0.95, 0.2, 0.05),
                ants=st.number_input("Karınca sayısı", min_value=1, max_value=150, value=30, step=1),
                iterations=st.number_input("İterasyon sayısı", min_value=1, max_value=500, value=100, step=1),
                seed=st.number_input("Rastgelelik tohumu", min_value=0, max_value=999999, value=42, step=1),
            )
            submitted = st.form_submit_button("Rotayı hesapla", type="primary", width="stretch", disabled=source == LIVE and not api_key and not cached_ready)
        if source == LIVE:
            if saved.get("matrix"):
                st.caption(f"Google matrisi yerel önbellekte ({saved.get('saved_at', 'tarih bilinmiyor')}). Matris tekrar istenmez; yeni durak sırasının yol çizgisi ve süresi için bir Google isteği gerekebilir.")
            if live_cache.CACHE_PATH.exists():
                if st.button("Google verisini yeniden çek", help="Önbelleği siler. Matris isteği günlük kotadan 225 eleman harcar."):
                    live_cache.clear()
                    st.session_state["runs"].pop(LIVE, None)
                    st.rerun()

    # Hesaplama
    if source == LIVE and submitted:
        st.session_state["runs"].pop(LIVE, None)
        try:
            st.session_state["runs"][LIVE] = run_live(parameters, api_key)
        except GOOGLE_ERRORS as error:
            st.error(google_error(error))
    elif source == DEMO and (submitted or DEMO not in st.session_state["runs"]):
        distances = demo_distance_matrix()
        st.session_state["runs"][DEMO] = Run(optimize_open_route(distances, parameters), parameters, distances)

    run = st.session_state["runs"].get(source)
    if source == DEMO:
        st.info("Örnek veri etkin. Gerçek araç yolu için veri kaynağını Canlı Google Maps olarak seç.")
    result_tab, locations_tab, matrix_tab = st.tabs(["Rota ve sonuçlar", "15 durak", "Mesafe matrisi"])
    with result_tab:
        if run:
            display_result(run, source, run.places)
        else:
            st.info("Canlı sürüş matrisini almak ve rotayı oluşturmak için Rotayı hesapla düğmesini kullan.")
    with locations_tab:
        display_locations(source, api_key)
    with matrix_tab:
        if run:
            headers = [stop["name"] for stop in LOCATIONS]
            st.caption("Metre cinsinden. Satır çıkış, sütun varış noktasıdır.")
            rows = [{"Çıkış": name, **dict(zip(headers, row))} for name, row in zip(headers, run.distances)]
            st.dataframe(rows, hide_index=True, width="stretch", height=470)
        else:
            st.info("Rota hesaplandığında yönlü mesafe matrisi burada görünecek.")
    if source == LIVE:
        st.caption("Google Maps · [Kullanım koşulları](https://www.google.com/help/terms_maps/) · [Gizlilik](https://policies.google.com/privacy)")


if __name__ == "__main__":
    main()
