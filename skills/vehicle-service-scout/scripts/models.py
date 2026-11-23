"""Data models and atomic JSON session persistence for Vehicle Service Scout."""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"
DEFAULT_DATA_DIR = Path.home() / ".vehicle-service-scout" / "sessions"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(value: str, max_len: int = 28) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return (cleaned[:max_len].strip("-")) or "item"


def resolve_data_dir(data_dir: str | Path | None = None) -> Path:
    if data_dir is not None:
        path = Path(data_dir).expanduser()
    elif os.environ.get("VEHICLE_SCOUT_DATA_DIR"):
        path = Path(os.environ["VEHICLE_SCOUT_DATA_DIR"]).expanduser()
    else:
        path = DEFAULT_DATA_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass
class RecallNotice:
    campaign_number: str
    component: str
    summary: str
    consequence: str = ""
    remedy: str = ""
    report_date: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecallNotice":
        return cls(
            campaign_number=str(data.get("campaign_number", "")),
            component=str(data.get("component", "")),
            summary=str(data.get("summary", "")),
            consequence=str(data.get("consequence", "")),
            remedy=str(data.get("remedy", "")),
            report_date=str(data.get("report_date", "")),
        )


@dataclass
class Vehicle:
    year: int
    make: str
    model: str
    trim: str = ""
    engine: str = ""
    mileage: int | None = None
    vin: str = ""
    open_recalls: list[RecallNotice] = field(default_factory=list)
    complaint_highlights: list[dict[str, Any]] = field(default_factory=list)

    def summary(self) -> str:
        return f"{self.year} {self.make} {self.model}".strip()

    def full_description(self) -> str:
        parts = [str(self.year), self.make, self.model]
        if self.trim:
            parts.append(self.trim)
        if self.engine:
            parts.append(f"({self.engine})")
        return " ".join(p for p in parts if p)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Vehicle":
        recalls = [RecallNotice.from_dict(r) for r in data.get("open_recalls", [])]
        return cls(
            year=int(data["year"]),
            make=str(data["make"]),
            model=str(data["model"]),
            trim=str(data.get("trim", "")),
            engine=str(data.get("engine", "")),
            mileage=int(data["mileage"]) if data.get("mileage") is not None else None,
            vin=str(data.get("vin", "")),
            open_recalls=recalls,
            complaint_highlights=list(data.get("complaint_highlights", [])),
        )


@dataclass
class Location:
    query: str
    lat: float | None = None
    lon: float | None = None
    cost_tier: str = "medium"
    sales_tax_rate: float | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Location":
        return cls(
            query=str(data.get("query", "")),
            lat=float(data["lat"]) if data.get("lat") is not None else None,
            lon=float(data["lon"]) if data.get("lon") is not None else None,
            cost_tier=str(data.get("cost_tier", "medium")),
            sales_tax_rate=(
                float(data["sales_tax_rate"])
                if data.get("sales_tax_rate") is not None
                else None
            ),
        )


@dataclass
class ServiceScope:
    mode: str  # "routine" | "diagnostic"
    catalog_key: str
    title: str
    symptoms: list[str] = field(default_factory=list)
    obd_codes: list[str] = field(default_factory=list)
    safety_flags: list[str] = field(default_factory=list)
    likely_causes: list[str] = field(default_factory=list)
    scope_notes: str = ""
    oem_parts_preferred: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ServiceScope":
        return cls(
            mode=str(data.get("mode", "routine")),
            catalog_key=str(data.get("catalog_key", "custom_service")),
            title=str(data.get("title", "Vehicle Service")),
            symptoms=list(data.get("symptoms", [])),
            obd_codes=list(data.get("obd_codes", [])),
            safety_flags=list(data.get("safety_flags", [])),
            likely_causes=list(data.get("likely_causes", [])),
            scope_notes=str(data.get("scope_notes", "")),
            oem_parts_preferred=bool(data.get("oem_parts_preferred", False)),
        )


@dataclass
class CostBaseline:
    catalog_key: str
    shop_type: str
    cost_tier: str
    parts_retail_low_usd: float
    parts_retail_expected_usd: float
    parts_retail_high_usd: float
    parts_markup_factor: float
    parts_shop_low_usd: float
    parts_shop_expected_usd: float
    parts_shop_high_usd: float
    labor_hours_low: float
    labor_hours_expected: float
    labor_hours_high: float
    labor_rate_usd: float
    labor_low_usd: float
    labor_expected_usd: float
    labor_high_usd: float
    shop_supplies_usd: float
    environmental_fees_usd: float
    environmental_fees_detail: list[dict[str, Any]] = field(default_factory=list)
    diagnostic_fee_usd: float = 0.0
    sales_tax_rate: float = 0.075
    tax_on_labor: bool = False
    tax_low_usd: float = 0.0
    tax_expected_usd: float = 0.0
    tax_high_usd: float = 0.0
    total_low_usd: float = 0.0
    total_expected_usd: float = 0.0
    total_high_usd: float = 0.0
    common_upsells_to_watch: list[str] = field(default_factory=list)
    rfq_specific_questions: list[str] = field(default_factory=list)
    notes: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CostBaseline":
        return cls(
            catalog_key=str(data.get("catalog_key", "custom_service")),
            shop_type=str(data.get("shop_type", "independent")),
            cost_tier=str(data.get("cost_tier", "medium")),
            parts_retail_low_usd=float(data.get("parts_retail_low_usd", 0.0)),
            parts_retail_expected_usd=float(data.get("parts_retail_expected_usd", 0.0)),
            parts_retail_high_usd=float(data.get("parts_retail_high_usd", 0.0)),
            parts_markup_factor=float(data.get("parts_markup_factor", 1.3)),
            parts_shop_low_usd=float(data.get("parts_shop_low_usd", 0.0)),
            parts_shop_expected_usd=float(data.get("parts_shop_expected_usd", 0.0)),
            parts_shop_high_usd=float(data.get("parts_shop_high_usd", 0.0)),
            labor_hours_low=float(data.get("labor_hours_low", 0.0)),
            labor_hours_expected=float(data.get("labor_hours_expected", 0.0)),
            labor_hours_high=float(data.get("labor_hours_high", 0.0)),
            labor_rate_usd=float(data.get("labor_rate_usd", 135.0)),
            labor_low_usd=float(data.get("labor_low_usd", 0.0)),
            labor_expected_usd=float(data.get("labor_expected_usd", 0.0)),
            labor_high_usd=float(data.get("labor_high_usd", 0.0)),
            shop_supplies_usd=float(data.get("shop_supplies_usd", 0.0)),
            environmental_fees_usd=float(data.get("environmental_fees_usd", 0.0)),
            environmental_fees_detail=list(data.get("environmental_fees_detail", [])),
            diagnostic_fee_usd=float(data.get("diagnostic_fee_usd", 0.0)),
            sales_tax_rate=float(data.get("sales_tax_rate", 0.075)),
            tax_on_labor=bool(data.get("tax_on_labor", False)),
            tax_low_usd=float(data.get("tax_low_usd", 0.0)),
            tax_expected_usd=float(data.get("tax_expected_usd", 0.0)),
            tax_high_usd=float(data.get("tax_high_usd", 0.0)),
            total_low_usd=float(data.get("total_low_usd", 0.0)),
            total_expected_usd=float(data.get("total_expected_usd", 0.0)),
            total_high_usd=float(data.get("total_high_usd", 0.0)),
            common_upsells_to_watch=list(data.get("common_upsells_to_watch", [])),
            rfq_specific_questions=list(data.get("rfq_specific_questions", [])),
            notes=str(data.get("notes", "")),
        )


VALID_QUOTE_STATUSES = {
    "not_started",
    "drafted",
    "sent",
    "replied",
    "no_response",
    "declined",
    "public_price",
}


@dataclass
class QuoteRecord:
    status: str = "not_started"
    sent_at: str = ""
    replied_at: str = ""
    response_hours: float | None = None
    parts_usd: float | None = None
    labor_usd: float | None = None
    environmental_fees_usd: float | None = None
    shop_supplies_usd: float | None = None
    diagnostic_fee_usd: float | None = None
    diagnostic_fee_waived: bool | None = None
    tax_usd: float | None = None
    total_usd: float | None = None
    is_itemized: bool = False
    parts_tier: str = ""  # "oem" | "aftermarket" | "unspecified"
    earliest_availability: str = ""
    raw_reply: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QuoteRecord":
        def _opt_float(key: str) -> float | None:
            val = data.get(key)
            return float(val) if val is not None else None

        def _opt_bool(key: str) -> bool | None:
            val = data.get(key)
            return bool(val) if val is not None else None

        return cls(
            status=str(data.get("status", "not_started")),
            sent_at=str(data.get("sent_at", "")),
            replied_at=str(data.get("replied_at", "")),
            response_hours=_opt_float("response_hours"),
            parts_usd=_opt_float("parts_usd"),
            labor_usd=_opt_float("labor_usd"),
            environmental_fees_usd=_opt_float("environmental_fees_usd"),
            shop_supplies_usd=_opt_float("shop_supplies_usd"),
            diagnostic_fee_usd=_opt_float("diagnostic_fee_usd"),
            diagnostic_fee_waived=_opt_bool("diagnostic_fee_waived"),
            tax_usd=_opt_float("tax_usd"),
            total_usd=_opt_float("total_usd"),
            is_itemized=bool(data.get("is_itemized", False)),
            parts_tier=str(data.get("parts_tier", "")),
            earliest_availability=str(data.get("earliest_availability", "")),
            raw_reply=str(data.get("raw_reply", "")),
        )


@dataclass
class Shop:
    shop_id: str
    name: str
    shop_type: str = "independent"  # independent | specialist | chain | dealership
    address: str = ""
    phone: str = ""
    email: str = ""
    contact_form_url: str = ""
    website: str = ""
    hours_summary: str = ""
    google_place_id: str = ""
    distance_miles: float | None = None
    lat: float | None = None
    lon: float | None = None
    google_rating: float | None = None
    google_review_count: int = 0
    review_highlights: list[str] = field(default_factory=list)
    secondary_source: str = ""  # e.g. "Carfax", "RepairPal", "Yelp"
    secondary_rating: float | None = None
    secondary_review_count: int = 0
    bbb_grade: str = "NR"
    bbb_accredited: bool | None = None
    bbb_complaints_3yr: int | None = None
    bbb_unresolved_complaints: int = 0
    bbb_profile_url: str = ""
    certifications: list[str] = field(default_factory=list)
    warranty_months: int | None = None
    warranty_miles: int | None = None
    published_specials: list[str] = field(default_factory=list)
    notes: str = ""
    quote: QuoteRecord = field(default_factory=QuoteRecord)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Shop":
        def _opt_float(key: str) -> float | None:
            val = data.get(key)
            return float(val) if val is not None else None

        def _opt_int(key: str) -> int | None:
            val = data.get(key)
            return int(val) if val is not None else None

        return cls(
            shop_id=str(data["shop_id"]),
            name=str(data["name"]),
            shop_type=str(data.get("shop_type", "independent")),
            address=str(data.get("address", "")),
            phone=str(data.get("phone", "")),
            email=str(data.get("email", "")),
            contact_form_url=str(data.get("contact_form_url", "")),
            website=str(data.get("website", "")),
            hours_summary=str(data.get("hours_summary", "")),
            google_place_id=str(data.get("google_place_id", "")),
            distance_miles=_opt_float("distance_miles"),
            lat=_opt_float("lat"),
            lon=_opt_float("lon"),
            google_rating=_opt_float("google_rating"),
            google_review_count=int(data.get("google_review_count", 0)),
            review_highlights=list(data.get("review_highlights", [])),
            secondary_source=str(data.get("secondary_source", "")),
            secondary_rating=_opt_float("secondary_rating"),
            secondary_review_count=int(data.get("secondary_review_count", 0)),
            bbb_grade=str(data.get("bbb_grade", "NR") or "NR"),
            bbb_accredited=(
                bool(data["bbb_accredited"])
                if data.get("bbb_accredited") is not None
                else None
            ),
            bbb_complaints_3yr=_opt_int("bbb_complaints_3yr"),
            bbb_unresolved_complaints=int(data.get("bbb_unresolved_complaints", 0)),
            bbb_profile_url=str(data.get("bbb_profile_url", "")),
            certifications=list(data.get("certifications", [])),
            warranty_months=_opt_int("warranty_months"),
            warranty_miles=_opt_int("warranty_miles"),
            published_specials=list(data.get("published_specials", [])),
            notes=str(data.get("notes", "")),
            quote=QuoteRecord.from_dict(data.get("quote", {})),
        )


@dataclass
class ScoringConfig:
    profile: str = "balanced"
    responsiveness_importance: str = "medium"  # off | low | medium | high
    max_distance_miles: float = 15.0
    custom_weights: dict[str, float] | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScoringConfig":
        return cls(
            profile=str(data.get("profile", "balanced")),
            responsiveness_importance=str(data.get("responsiveness_importance", "medium")),
            max_distance_miles=float(data.get("max_distance_miles", 15.0)),
            custom_weights=(
                {k: float(v) for k, v in data["custom_weights"].items()}
                if data.get("custom_weights")
                else None
            ),
        )


@dataclass
class Session:
    session_id: str
    created_at: str
    updated_at: str
    vehicle: Vehicle
    location: Location
    service: ServiceScope
    target_shop_count: int = 5
    baseline: CostBaseline | None = None
    shops: list[Shop] = field(default_factory=list)
    scoring_config: ScoringConfig = field(default_factory=ScoringConfig)

    def get_shop(self, shop_id: str) -> Shop:
        for shop in self.shops:
            if shop.shop_id == shop_id:
                return shop
        raise KeyError(f"Shop '{shop_id}' not found in session '{self.session_id}'")

    def next_shop_id(self, name: str) -> str:
        base = slugify(name, max_len=24)
        existing = {s.shop_id for s in self.shops}
        if base not in existing:
            return base
        idx = 2
        while f"{base}-{idx}" in existing:
            idx += 1
        return f"{base}-{idx}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Session":
        baseline = (
            CostBaseline.from_dict(data["baseline"]) if data.get("baseline") else None
        )
        shops = [Shop.from_dict(s) for s in data.get("shops", [])]
        scoring_config = ScoringConfig.from_dict(data.get("scoring_config", {}))
        return cls(
            session_id=str(data["session_id"]),
            created_at=str(data.get("created_at", "")),
            updated_at=str(data.get("updated_at", "")),
            vehicle=Vehicle.from_dict(data["vehicle"]),
            location=Location.from_dict(data["location"]),
            service=ServiceScope.from_dict(data["service"]),
            target_shop_count=int(data.get("target_shop_count", 5)),
            baseline=baseline,
            shops=shops,
            scoring_config=scoring_config,
        )


class SessionStore:
    """Atomic JSON storage for comparison sessions."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = resolve_data_dir(data_dir)

    def _path(self, session_id: str) -> Path:
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", session_id)
        if not safe_id:
            raise ValueError("Invalid session_id")
        return self.data_dir / f"{safe_id}.json"

    def generate_session_id(self, vehicle: Vehicle, service_key: str) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        short = uuid.uuid4().hex[:6]
        return f"{stamp}-{slugify(vehicle.make, 10)}-{slugify(vehicle.model, 10)}-{slugify(service_key, 12)}-{short}"

    def save(self, session: Session) -> Path:
        session.updated_at = utc_now_iso()
        target = self._path(session.session_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(session.to_dict(), indent=2), encoding="utf-8")
        tmp.replace(target)
        return target

    def load(self, session_id: str) -> Session:
        target = self._path(session_id)
        if not target.exists():
            raise FileNotFoundError(f"Session '{session_id}' not found at {target}")
        data = json.loads(target.read_text(encoding="utf-8"))
        return Session.from_dict(data)

    def list_sessions(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for path in sorted(self.data_dir.glob("*.json"), reverse=True):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                v = data.get("vehicle", {})
                s = data.get("service", {})
                results.append(
                    {
                        "session_id": data.get("session_id", path.stem),
                        "updated_at": data.get("updated_at", ""),
                        "vehicle": f"{v.get('year', '')} {v.get('make', '')} {v.get('model', '')}".strip(),
                        "service": s.get("title", ""),
                        "mode": s.get("mode", ""),
                        "shop_count": len(data.get("shops", [])),
                    }
                )
            except Exception:
                continue
        return results
