"""Shop discovery via Google Places API (New) with zero-key web-search fallback."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

try:
    from .geo import estimate_driving_miles, geocode_query
    from .models import Session, Shop
except ImportError:
    from geo import estimate_driving_miles, geocode_query
    from models import Session, Shop

PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
PLACES_FIELD_MASK = ",".join(
    [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.nationalPhoneNumber",
        "places.websiteUri",
        "places.rating",
        "places.userRatingCount",
        "places.regularOpeningHours.weekdayDescriptions",
        "places.reviews",
        "places.businessStatus",
        "places.primaryType",
    ]
)

CHAIN_KEYWORDS = (
    "firestone",
    "midas",
    "meineke",
    "pep boys",
    "jiffy lube",
    "valvoline",
    "goodyear",
    "ntb",
    "christian brothers",
    "monro",
    "take 5",
    "discount tire",
    "les schwab",
    "belle tire",
    "big o tires",
    "grease monkey",
    "precision tune",
)
DEALER_KEYWORDS = (
    "dealership",
    "chevrolet",
    "toyota of",
    "honda of",
    "ford of",
    "subaru of",
    "nissan of",
    "bmw of",
    "mercedes",
    "audi of",
    "lexus of",
    "kia of",
    "hyundai of",
    "volkswagen of",
    "mazda of",
)


def classify_shop_type(name: str, make: str = "", primary_type: str = "") -> str:
    lower = (name or "").lower()
    make_lower = (make or "").strip().lower()
    if primary_type == "car_dealer" or any(kw in lower for kw in DEALER_KEYWORDS):
        return "dealership"
    if any(kw in lower for kw in CHAIN_KEYWORDS):
        return "chain"
    if make_lower and make_lower in lower:
        return "specialist"
    if any(kw in lower for kw in ("european", "import", "japanese", "transmission", "brake", "alignment", "muffler", "hybrid")):
        return "specialist"
    return "independent"


def build_agent_search_queries(session: Session) -> list[str]:
    """Generate targeted web search queries when no Google Places API key is set."""
    loc = session.location.query
    make = session.vehicle.make
    service = session.service.title
    return [
        f"best independent auto repair shops near {loc} reviews",
        f"{make} specialist auto repair shop near {loc}",
        f'"{service}" auto shop near {loc} price estimate',
        f"AAA approved OR ASE certified auto repair near {loc}",
    ]


def _extract_review_highlights(reviews: list[dict[str, Any]], max_items: int = 3) -> list[str]:
    highlights: list[str] = []
    for rev in reviews or []:
        text_obj = rev.get("text") or {}
        snippet = " ".join(str(text_obj.get("text", "")).split())
        rating = rev.get("rating")
        if snippet:
            prefix = f"[{rating}★] " if rating is not None else ""
            highlights.append(f"{prefix}{snippet[:180]}")
        if len(highlights) >= max_items:
            break
    return highlights


def _parse_place_to_shop(
    place: dict[str, Any],
    session: Session,
    origin_coords: tuple[float, float] | None,
) -> Shop | None:
    if place.get("businessStatus") and place.get("businessStatus") != "OPERATIONAL":
        return None

    display_name = (place.get("displayName") or {}).get("text") or ""
    if not display_name:
        return None

    loc_obj = place.get("location") or {}
    lat = float(loc_obj["latitude"]) if loc_obj.get("latitude") is not None else None
    lon = float(loc_obj["longitude"]) if loc_obj.get("longitude") is not None else None

    dist: float | None = None
    if origin_coords and lat is not None and lon is not None:
        dist = estimate_driving_miles(origin_coords[0], origin_coords[1], lat, lon)

    hours_list = (place.get("regularOpeningHours") or {}).get("weekdayDescriptions") or []
    hours_summary = "; ".join(hours_list[:2]) + (" ..." if len(hours_list) > 2 else "") if hours_list else ""

    shop_type = classify_shop_type(
        display_name,
        make=session.vehicle.make,
        primary_type=str(place.get("primaryType") or ""),
    )

    return Shop(
        shop_id=session.next_shop_id(display_name),
        name=display_name,
        shop_type=shop_type,
        address=str(place.get("formattedAddress") or ""),
        phone=str(place.get("nationalPhoneNumber") or ""),
        website=str(place.get("websiteUri") or ""),
        hours_summary=hours_summary,
        google_place_id=str(place.get("id") or ""),
        distance_miles=dist,
        lat=lat,
        lon=lon,
        google_rating=float(place["rating"]) if place.get("rating") is not None else None,
        google_review_count=int(place.get("userRatingCount") or 0),
        review_highlights=_extract_review_highlights(place.get("reviews") or []),
    )


def discover_shops(
    session: Session,
    *,
    limit: int = 5,
    radius_miles: float | None = None,
    api_key: str | None = None,
    timeout: float = 12.0,
) -> dict[str, Any]:
    """
    Discover local auto shops using Google Places API (New) if GOOGLE_PLACES_API_KEY is available.
    Falls back cleanly to structured agent web-search queries when no key is configured.
    """
    key = (api_key or os.environ.get("GOOGLE_PLACES_API_KEY") or "").strip()
    if not key:
        return {
            "mode": "agent_web_search",
            "ok": True,
            "message": (
                "GOOGLE_PLACES_API_KEY is not set. Use your web search tool with the suggested "
                "queries below to find 5 local shops, then record each via `scout.py add-shop`."
            ),
            "suggested_queries": build_agent_search_queries(session),
            "shops": [],
        }

    # Resolve origin coordinates if missing
    origin_coords: tuple[float, float] | None = None
    if session.location.lat is not None and session.location.lon is not None:
        origin_coords = (session.location.lat, session.location.lon)
    else:
        origin_coords = geocode_query(session.location.query)
        if origin_coords:
            session.location.lat, session.location.lon = origin_coords

    search_radius_miles = radius_miles or session.scoring_config.max_distance_miles or 15.0
    radius_meters = min(max(search_radius_miles * 1609.34, 1500.0), 50000.0)

    query_text = f"auto repair mechanic shop {session.vehicle.make} near {session.location.query}"
    body: dict[str, Any] = {
        "textQuery": query_text,
        "includedType": "car_repair",
        "maxResultCount": min(max(limit * 2, 10), 20),
        "languageCode": "en",
    }
    if origin_coords:
        body["locationBias"] = {
            "circle": {
                "center": {"latitude": origin_coords[0], "longitude": origin_coords[1]},
                "radius": radius_meters,
            }
        }

    req = urllib.request.Request(
        PLACES_TEXT_SEARCH_URL,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": key,
            "X-Goog-FieldMask": PLACES_FIELD_MASK,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:300]
        return {
            "mode": "google_places_error",
            "ok": False,
            "error": f"Google Places API HTTP {exc.code}: {err_body}",
            "suggested_queries": build_agent_search_queries(session),
            "shops": [],
        }
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {
            "mode": "google_places_error",
            "ok": False,
            "error": f"Google Places API request failed: {exc}",
            "suggested_queries": build_agent_search_queries(session),
            "shops": [],
        }

    candidates: list[Shop] = []
    seen_place_ids: set[str] = {s.google_place_id for s in session.shops if s.google_place_id}
    for place in payload.get("places") or []:
        place_id = str(place.get("id") or "")
        if place_id and place_id in seen_place_ids:
            continue
        shop = _parse_place_to_shop(place, session, origin_coords)
        if not shop:
            continue
        if shop.distance_miles is not None and shop.distance_miles > search_radius_miles * 1.5:
            continue
        candidates.append(shop)
        if place_id:
            seen_place_ids.add(place_id)

    # Sort candidates by Bayesian-style quality + review volume so top picks are strong & established
    def _candidate_rank(s: Shop) -> float:
        r = s.google_rating or 3.5
        v = s.google_review_count or 0
        bayes = (v * r + 20.0 * 4.0) / (v + 20.0)
        dist_pen = (s.distance_miles or 5.0) * 0.02
        return bayes - dist_pen

    candidates.sort(key=_candidate_rank, reverse=True)
    selected = candidates[:limit]

    # Re-assign clean unique IDs against session + selected batch
    assigned_ids = {s.shop_id for s in session.shops}
    for shop in selected:
        base_id = shop.shop_id
        if base_id in assigned_ids:
            idx = 2
            while f"{base_id}-{idx}" in assigned_ids:
                idx += 1
            shop.shop_id = f"{base_id}-{idx}"
        assigned_ids.add(shop.shop_id)

    return {
        "mode": "google_places_api",
        "ok": True,
        "found_count": len(candidates),
        "selected_count": len(selected),
        "shops": selected,
    }
