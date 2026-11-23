"""Geolocation and distance helpers (Haversine + road factor, optional free Nominatim geocode)."""

from __future__ import annotations

import json
import math
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

EARTH_RADIUS_MILES = 3958.7613
DEFAULT_ROAD_FACTOR = 1.25
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "VehicleServiceScout/1.0 (local-skill; non-commercial)"
GEOCODE_CACHE_FILE = Path.home() / ".vehicle-service-scout" / "geocode_cache.json"


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle straight-line distance in miles between two WGS84 coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_MILES * c


def estimate_driving_miles(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    road_factor: float = DEFAULT_ROAD_FACTOR,
) -> float:
    """Estimate driving distance from coordinates using Haversine * road winding factor."""
    straight = haversine_miles(lat1, lon1, lat2, lon2)
    return round(straight * road_factor, 2)


def _load_cache(cache_path: Path = GEOCODE_CACHE_FILE) -> dict[str, dict[str, Any]]:
    try:
        if cache_path.exists():
            return json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_cache(cache: dict[str, dict[str, Any]], cache_path: Path = GEOCODE_CACHE_FILE) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    except Exception:
        pass


def geocode_query(
    query: str,
    timeout: float = 8.0,
    cache_path: Path = GEOCODE_CACHE_FILE,
) -> tuple[float, float] | None:
    """Best-effort free geocoding via OpenStreetMap Nominatim with local caching."""
    normalized = " ".join((query or "").strip().split())
    if not normalized:
        return None

    cache = _load_cache(cache_path)
    key = normalized.lower()
    if key in cache:
        entry = cache[key]
        return float(entry["lat"]), float(entry["lon"])

    params = urllib.parse.urlencode(
        {"q": normalized, "format": "json", "limit": 1, "countrycodes": "us"}
    )
    url = f"{NOMINATIM_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None

    if not payload:
        return None

    lat = float(payload[0]["lat"])
    lon = float(payload[0]["lon"])
    cache[key] = {"lat": lat, "lon": lon, "display_name": payload[0].get("display_name", "")}
    _save_cache(cache, cache_path)
    return lat, lon
