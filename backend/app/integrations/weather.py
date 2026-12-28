"""Real-time BMKG public weather API adapter with GPS coordinates matching."""
import math
from typing import Any, Optional
import httpx

from app.core.config import get_settings
from app.utils.formatters import utc_now

settings = get_settings()

# Official BMKG ADM4 village codes mapped to major agricultural hubs in Indonesia
BMKG_ADM4_POINTS = [
    {"adm4": "32.01.30.2003", "label": "Dramaga, Kab. Bogor", "city": "bogor", "lat": -6.5579, "lon": 106.7263},
    {"adm4": "32.01.15.2004", "label": "Ciampea, Kab. Bogor", "city": "ciampea", "lat": -6.5521, "lon": 106.6974},
    {"adm4": "32.03.11.2001", "label": "Pacet, Kab. Cianjur", "city": "cianjur", "lat": -6.7316, "lon": 107.0439},
    {"adm4": "32.04.12.2001", "label": "Lembang / Bandung", "city": "bandung", "lat": -6.8147, "lon": 107.6177},
    {"adm4": "32.05.01.1001", "label": "Garut Kota, Jawa Barat", "city": "garut", "lat": -7.2278, "lon": 107.9087},
    {"adm4": "33.29.09.1001", "label": "Brebes, Jawa Tengah", "city": "brebes", "lat": -6.8705, "lon": 109.0445},
    {"adm4": "33.08.10.2001", "label": "Magelang, Jawa Tengah", "city": "magelang", "lat": -7.4797, "lon": 110.2177},
    {"adm4": "34.71.01.1001", "label": "Yogyakarta, DIY", "city": "yogyakarta", "lat": -7.7956, "lon": 110.3695},
    {"adm4": "35.78.04.1001", "label": "Surabaya, Jawa Timur", "city": "surabaya", "lat": -7.2575, "lon": 112.7521},
    {"adm4": "35.79.01.1001", "label": "Batu / Malang, Jawa Timur", "city": "malang", "lat": -7.8712, "lon": 112.5269},
    {"adm4": "31.75.04.1001", "label": "Kramat Jati, Jakarta Timur", "city": "jakarta", "lat": -6.2718, "lon": 106.8660},
    {"adm4": "32.76.01.1001", "label": "Depok, Jawa Barat", "city": "depok", "lat": -6.4025, "lon": 106.7942},
]

DEFAULT_BMKG_ENDPOINT = "https://api.bmkg.go.id/publik/prakiraan-cuaca"


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def resolve_bmkg_adm4(
    city: str = "Bogor",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> dict[str, Any]:
    if lat is not None and lon is not None:
        nearest = min(BMKG_ADM4_POINTS, key=lambda p: _haversine_km(lat, lon, p["lat"], p["lon"]))
        dist = round(_haversine_km(lat, lon, nearest["lat"], nearest["lon"]), 1)
        return {**nearest, "distance_km": dist}

    city_l = (city or "bogor").lower()
    for p in BMKG_ADM4_POINTS:
        if p["city"] in city_l or city_l in p["label"].lower():
            return {**p, "distance_km": 0.0}
    return {**BMKG_ADM4_POINTS[0], "distance_km": 0.0}


def _build_agronomy_advisory(condition: str, humidity: float, temp: float) -> tuple[str, str]:
    cond_l = condition.lower()
    if "hujan petir" in cond_l or "lebat" in cond_l:
        return (
            "Tinggi",
            "BMKG mendeteksi potensi hujan lebat/petir. Segera pastikan drainase bedengan lancar, "
            "tunda pemupukan daun & penyemprotan, serta waspadai penyakit jamur/busuk buah.",
        )
    if "hujan" in cond_l or humidity >= 82:
        return (
            "Sedang–Tinggi",
            "Kelembapan udara tinggi berpotensi memicu jamur atau bercak daun. Lakukan inspeksi bagian "
            "bawah daun pada pagi hari dan jaga sirkulasi udara di area tanam.",
        )
    if temp >= 32 and humidity <= 60:
        return (
            "Rendah (Waspada Kering)",
            "Suhu cukup panas dengan kelembapan rendah. Tambah frekuensi irigasi tetes pada pagi/sore hari "
            "untuk mencegah layu dan menjaga pembentukan buah.",
        )
    return (
        "Rendah",
        "Cuaca relatif kondusif untuk perawatan rutin, pemupukan berimbang, dan pengamatan hama berkala.",
    )


def fetch_weather_for_location(
    location_label: str,
    city: str = "Bogor",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> dict[str, Any]:
    """Fetch live weather from BMKG public API; gracefully fallback with honest SAMPLE label."""
    now_iso = utc_now().isoformat()
    point = resolve_bmkg_adm4(city=city, lat=lat, lon=lon)
    endpoint = settings.BMKG_API_BASE_URL.strip() or DEFAULT_BMKG_ENDPOINT

    try:
        with httpx.Client(timeout=5.5, headers={"User-Agent": "PANGANKU-V2/1.0"}) as client:
            resp = client.get(endpoint, params={"adm4": point["adm4"]})
            resp.raise_for_status()
            payload = resp.json()

        data_list = payload.get("data") or []
        if data_list:
            lokasi = data_list[0].get("lokasi") or {}
            cuaca_groups = data_list[0].get("cuaca") or []
            # Pick the nearest upcoming forecast slot
            first_slot = None
            for grp in cuaca_groups:
                if isinstance(grp, list) and len(grp) > 0:
                    first_slot = grp[0]
                    break
            if first_slot:
                condition = str(first_slot.get("weather_desc") or "Berawan")
                temp = float(first_slot.get("t", 28.0))
                humidity = float(first_slot.get("hu", 75.0))
                wind_kmh = float(first_slot.get("ws", 0.0))
                risk, advisory = _build_agronomy_advisory(condition, humidity, temp)
                loc_display = ", ".join(
                    x for x in [lokasi.get("desa"), lokasi.get("kecamatan"), lokasi.get("kotkab")] if x
                ) or point["label"]
                forecast_preview = []
                for grp in cuaca_groups[:2]:
                    for slot in (grp[:3] if isinstance(grp, list) else []):
                        forecast_preview.append(
                            {
                                "local_datetime": slot.get("local_datetime"),
                                "condition": slot.get("weather_desc"),
                                "temp_c": slot.get("t"),
                                "humidity_pct": slot.get("hu"),
                                "wind_kmh": slot.get("ws"),
                            }
                        )
                return {
                    "location": loc_display,
                    "city": lokasi.get("kotkab") or city,
                    "adm4": point["adm4"],
                    "latitude": lat if lat is not None else float(lokasi.get("lat") or point["lat"]),
                    "longitude": lon if lon is not None else float(lokasi.get("lon") or point["lon"]),
                    "gps_active": lat is not None and lon is not None,
                    "distance_to_station_km": point.get("distance_km", 0.0),
                    "condition": condition,
                    "temperature_c": temp,
                    "humidity_pct": humidity,
                    "wind_kmh": wind_kmh,
                    "rainfall_risk": risk,
                    "advisory": advisory,
                    "forecast": forecast_preview[:6],
                    "source": f"BMKG API Publik Real-Time (ADM4: {point['adm4']})",
                    "data_type": "LIVE",
                    "retrieved_at": now_iso,
                }
    except Exception:
        pass

    return {
        "location": location_label or point["label"],
        "city": city,
        "adm4": point["adm4"],
        "latitude": lat if lat is not None else point["lat"],
        "longitude": lon if lon is not None else point["lon"],
        "gps_active": lat is not None and lon is not None,
        "distance_to_station_km": point.get("distance_km", 0.0),
        "condition": "Berawan — Potensi Hujan Ringan Sore",
        "temperature_c": 27.8,
        "humidity_pct": 78,
        "wind_kmh": 9.4,
        "rainfall_risk": "Sedang",
        "advisory": (
            "Server BMKG publik tidak terjangkau saat ini sehingga menampilkan data contoh sementara. "
            "Periksa drainase bedengan dan pantau kelembapan daun secara berkala."
        ),
        "forecast": [],
        "source": "Fallback Lokal (BMKG Publik Sementara Tidak Terjangkau)",
        "data_type": "SAMPLE",
        "retrieved_at": now_iso,
    }
