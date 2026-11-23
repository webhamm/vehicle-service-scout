"""Free, zero-API-key NHTSA vPIC (VIN decode), Safety Recalls, and Complaint Summary client."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from typing import Any

try:
    from .models import RecallNotice
except ImportError:
    from models import RecallNotice

USER_AGENT = "VehicleServiceScout/1.0 (local-skill)"
VPIC_DECODE_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}?format=json"
NHTSA_RECALLS_URL = "https://api.nhtsa.gov/recalls/recallsByVehicle"
NHTSA_COMPLAINTS_URL = "https://api.nhtsa.gov/complaints/complaintsByVehicle"


def _fetch_json(url: str, timeout: float = 10.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def decode_vin(vin: str, timeout: float = 10.0) -> dict[str, Any]:
    """Decode a 17-character VIN using the free US NHTSA vPIC API."""
    cleaned = "".join(ch for ch in (vin or "").strip().upper() if ch.isalnum())
    if len(cleaned) != 17:
        return {"ok": False, "error": "VIN must be exactly 17 alphanumeric characters.", "vin": cleaned}

    url = VPIC_DECODE_URL.format(vin=urllib.parse.quote(cleaned))
    try:
        payload = _fetch_json(url, timeout=timeout)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": f"NHTSA vPIC lookup failed: {exc}", "vin": cleaned}

    results = payload.get("Results") or []
    if not results:
        return {"ok": False, "error": "No vehicle data returned by NHTSA vPIC.", "vin": cleaned}

    row = results[0]
    disp_l = (row.get("DisplacementL") or "").strip()
    cylinders = (row.get("EngineCylinders") or "").strip()
    fuel = (row.get("FuelTypePrimary") or "").strip()
    engine_parts = []
    if disp_l:
        engine_parts.append(f"{disp_l}L")
    if cylinders:
        engine_parts.append(f"{cylinders}-cyl")
    if fuel:
        engine_parts.append(fuel)

    year_raw = (row.get("ModelYear") or "").strip()
    year_val = int(year_raw) if year_raw.isdigit() else None

    return {
        "ok": True,
        "vin": cleaned,
        "year": year_val,
        "make": (row.get("Make") or "").strip().title(),
        "model": (row.get("Model") or "").strip(),
        "trim": (row.get("Trim") or row.get("Series") or "").strip(),
        "body_class": (row.get("BodyClass") or "").strip(),
        "drive_type": (row.get("DriveType") or "").strip(),
        "engine": " ".join(engine_parts),
        "error_code": (row.get("ErrorCode") or "").strip(),
    }


def fetch_recalls(make: str, model: str, year: int, timeout: float = 10.0) -> dict[str, Any]:
    """Fetch open safety recalls from api.nhtsa.gov for a Year/Make/Model."""
    params = urllib.parse.urlencode(
        {"make": make.strip(), "model": model.strip(), "modelYear": str(year)}
    )
    url = f"{NHTSA_RECALLS_URL}?{params}"
    try:
        payload = _fetch_json(url, timeout=timeout)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": f"NHTSA recalls lookup failed: {exc}", "recalls": []}

    recalls: list[RecallNotice] = []
    for item in payload.get("results") or []:
        recalls.append(
            RecallNotice(
                campaign_number=str(item.get("NHTSACampaignNumber", "")),
                component=str(item.get("Component", "")),
                summary=str(item.get("Summary", "")),
                consequence=str(item.get("Conequence") or item.get("Consequence") or ""),
                remedy=str(item.get("Remedy", "")),
                report_date=str(item.get("ReportReceivedDate", "")),
            )
        )
    return {"ok": True, "count": len(recalls), "recalls": recalls}


def fetch_complaint_summary(
    make: str,
    model: str,
    year: int,
    symptom_keywords: list[str] | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Summarize NHTSA owner complaints by component to highlight common known failures."""
    params = urllib.parse.urlencode(
        {"make": make.strip(), "model": model.strip(), "modelYear": str(year)}
    )
    url = f"{NHTSA_COMPLAINTS_URL}?{params}"
    try:
        payload = _fetch_json(url, timeout=timeout)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "error": f"NHTSA complaints lookup failed: {exc}",
            "total_complaints": 0,
            "top_components": [],
            "symptom_matches": [],
        }

    items = payload.get("results") or []
    counter: Counter[str] = Counter()
    keywords = [kw.strip().lower() for kw in (symptom_keywords or []) if kw.strip()]
    symptom_matches: list[dict[str, Any]] = []

    for item in items:
        comp = str(item.get("components") or "UNKNOWN").strip()
        counter[comp] += 1
        if keywords and len(symptom_matches) < 5:
            blob = f"{comp} {item.get('summary', '')}".lower()
            if any(kw in blob for kw in keywords):
                symptom_matches.append(
                    {
                        "component": comp,
                        "date": str(item.get("dateOfIncident") or item.get("dateComplaintFiled") or ""),
                        "summary": str(item.get("summary") or "")[:280],
                    }
                )

    top_components = [
        {"component": comp, "count": count} for comp, count in counter.most_common(6)
    ]
    return {
        "ok": True,
        "total_complaints": len(items),
        "top_components": top_components,
        "symptom_matches": symptom_matches,
    }
