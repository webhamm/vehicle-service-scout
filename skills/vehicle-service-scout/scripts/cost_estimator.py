"""Baseline vehicle repair cost estimator (parts, labor, supplies, environmental fees, tax)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

try:
    from .models import ASSETS_DIR, CostBaseline
except ImportError:
    from models import ASSETS_DIR, CostBaseline


def load_service_catalog(path: Path | None = None) -> dict[str, Any]:
    target = path or (ASSETS_DIR / "service_catalog.json")
    return json.loads(target.read_text(encoding="utf-8"))


def load_regional_rates(path: Path | None = None) -> dict[str, Any]:
    target = path or (ASSETS_DIR / "regional_labor_rates.json")
    return json.loads(target.read_text(encoding="utf-8"))


def infer_cost_tier_from_location(location_query: str) -> str:
    """Infer rough metro cost tier from a 5-digit US ZIP code when not specified."""
    rates = load_regional_rates()
    match = re.search(r"\b(\d{5})\b", location_query or "")
    if not match:
        return "medium"
    zip_code = match.group(1)
    if any(zip_code.startswith(prefix) for prefix in rates.get("very_high_cost_zip_prefixes", [])):
        return "very_high"
    if any(zip_code.startswith(prefix) for prefix in rates.get("high_cost_zip_prefixes", [])):
        return "high"
    return "medium"


def list_catalog_services() -> list[dict[str, Any]]:
    catalog = load_service_catalog()
    rows = []
    for key, spec in catalog.get("services", {}).items():
        rows.append(
            {
                "key": key,
                "title": spec["title"],
                "category": spec["category"],
                "labor_hours_expected": spec["labor_hours"]["expected"],
                "parts_retail_expected_usd": spec["parts_retail_usd"]["expected"],
                "environmental_fees": spec.get("environmental_fees", []),
            }
        )
    return rows


def estimate_baseline(
    catalog_key: str,
    *,
    mode: str = "routine",
    cost_tier: str = "medium",
    shop_type: str = "independent",
    parts_retail_low: float | None = None,
    parts_retail_expected: float | None = None,
    parts_retail_high: float | None = None,
    parts_markup_factor: float | None = None,
    labor_hours_low: float | None = None,
    labor_hours_expected: float | None = None,
    labor_hours_high: float | None = None,
    labor_rate_usd: float | None = None,
    shop_supplies_pct: float | None = None,
    shop_supplies_cap_usd: float | None = None,
    environmental_fee_override_usd: float | None = None,
    diagnostic_fee_usd: float | None = None,
    sales_tax_rate: float | None = None,
    tax_on_labor: bool = False,
    oem_parts_preferred: bool = False,
    notes: str = "",
) -> CostBaseline:
    """Compute a transparent Low / Expected / High local baseline cost."""
    catalog = load_service_catalog()
    rates = load_regional_rates()
    services = catalog.get("services", {})
    spec = services.get(catalog_key) or services["custom_service"]

    tier_key = cost_tier if cost_tier in rates["labor_rates_usd"] else "medium"
    type_key = shop_type if shop_type in rates["labor_rates_usd"][tier_key] else "independent"

    hourly_rate = (
        float(labor_rate_usd)
        if labor_rate_usd is not None
        else float(rates["labor_rates_usd"][tier_key][type_key])
    )
    tax_rate = (
        float(sales_tax_rate)
        if sales_tax_rate is not None
        else float(rates["default_tax_rate_by_tier"][tier_key])
    )

    # Parts retail baseline (with optional OEM uplift of ~20% if caller did not override)
    oem_factor = 1.20 if (oem_parts_preferred and parts_retail_expected is None) else 1.0
    p_exp = (
        float(parts_retail_expected)
        if parts_retail_expected is not None
        else round(float(spec["parts_retail_usd"]["expected"]) * oem_factor, 2)
    )
    p_low = (
        float(parts_retail_low)
        if parts_retail_low is not None
        else (
            round(p_exp * 0.78, 2)
            if parts_retail_expected is not None
            else round(float(spec["parts_retail_usd"]["low"]) * oem_factor, 2)
        )
    )
    p_high = (
        float(parts_retail_high)
        if parts_retail_high is not None
        else (
            round(p_exp * 1.32, 2)
            if parts_retail_expected is not None
            else round(float(spec["parts_retail_usd"]["high"]) * oem_factor, 2)
        )
    )

    markup = (
        float(parts_markup_factor)
        if parts_markup_factor is not None
        else float(spec.get("parts_markup_factor", catalog["default_parts_markup_factor"]))
    )

    parts_shop_low = round(p_low * markup, 2)
    parts_shop_exp = round(p_exp * markup, 2)
    parts_shop_high = round(p_high * markup, 2)

    # Labor hours & cost
    lh_exp = (
        float(labor_hours_expected)
        if labor_hours_expected is not None
        else float(spec["labor_hours"]["expected"])
    )
    lh_low = (
        float(labor_hours_low)
        if labor_hours_low is not None
        else (
            round(lh_exp * 0.8, 2)
            if labor_hours_expected is not None
            else float(spec["labor_hours"]["low"])
        )
    )
    lh_high = (
        float(labor_hours_high)
        if labor_hours_high is not None
        else (
            round(lh_exp * 1.3, 2)
            if labor_hours_expected is not None
            else float(spec["labor_hours"]["high"])
        )
    )

    labor_low = round(lh_low * hourly_rate, 2)
    labor_exp = round(lh_exp * hourly_rate, 2)
    labor_high = round(lh_high * hourly_rate, 2)

    # Shop supplies fee (capped)
    supplies_pct = (
        float(shop_supplies_pct)
        if shop_supplies_pct is not None
        else float(spec.get("shop_supplies_pct", catalog["default_shop_supplies_pct"]))
    )
    supplies_cap = (
        float(shop_supplies_cap_usd)
        if shop_supplies_cap_usd is not None
        else float(catalog["default_shop_supplies_cap_usd"])
    )
    shop_supplies = round(min(labor_exp * supplies_pct, supplies_cap), 2)

    # Environmental / hazardous disposal fees
    fee_schedule = catalog.get("environmental_fee_schedule", {})
    env_detail: list[dict[str, Any]] = []
    if environmental_fee_override_usd is not None:
        env_total = round(float(environmental_fee_override_usd), 2)
        if env_total > 0:
            env_detail.append({"key": "custom", "label": "Environmental / disposal fees", "usd": env_total})
    else:
        for fee_key in spec.get("environmental_fees", []):
            entry = fee_schedule.get(fee_key)
            if entry:
                env_detail.append(
                    {"key": fee_key, "label": entry["label"], "usd": float(entry["usd"])}
                )
        env_total = round(sum(item["usd"] for item in env_detail), 2)

    # Diagnostic fee (only added automatically for diagnostic mode unless catalog_key already is diagnostic_inspection)
    if diagnostic_fee_usd is not None:
        diag_fee = round(float(diagnostic_fee_usd), 2)
    elif mode == "diagnostic" and catalog_key != "diagnostic_inspection":
        diag_fee = float(rates["default_diagnostic_fee_by_tier"][tier_key])
    else:
        diag_fee = 0.0

    # Sales tax calculation (parts + shop supplies by default; optionally labor)
    def _calc_tax(p_val: float, l_val: float) -> float:
        taxable = p_val + shop_supplies + (l_val if tax_on_labor else 0.0)
        return round(taxable * tax_rate, 2)

    tax_low = _calc_tax(parts_shop_low, labor_low)
    tax_exp = _calc_tax(parts_shop_exp, labor_exp)
    tax_high = _calc_tax(parts_shop_high, labor_high)

    # Low total assumes diagnostic fee may be waived/credited toward repair
    total_low = round(parts_shop_low + labor_low + shop_supplies + env_total + tax_low, 2)
    total_exp = round(parts_shop_exp + labor_exp + shop_supplies + env_total + tax_exp, 2)
    total_high = round(parts_shop_high + labor_high + shop_supplies + env_total + diag_fee + tax_high, 2)

    return CostBaseline(
        catalog_key=catalog_key if catalog_key in services else "custom_service",
        shop_type=type_key,
        cost_tier=tier_key,
        parts_retail_low_usd=p_low,
        parts_retail_expected_usd=p_exp,
        parts_retail_high_usd=p_high,
        parts_markup_factor=markup,
        parts_shop_low_usd=parts_shop_low,
        parts_shop_expected_usd=parts_shop_exp,
        parts_shop_high_usd=parts_shop_high,
        labor_hours_low=lh_low,
        labor_hours_expected=lh_exp,
        labor_hours_high=lh_high,
        labor_rate_usd=hourly_rate,
        labor_low_usd=labor_low,
        labor_expected_usd=labor_exp,
        labor_high_usd=labor_high,
        shop_supplies_usd=shop_supplies,
        environmental_fees_usd=env_total,
        environmental_fees_detail=env_detail,
        diagnostic_fee_usd=diag_fee,
        sales_tax_rate=tax_rate,
        tax_on_labor=tax_on_labor,
        tax_low_usd=tax_low,
        tax_expected_usd=tax_exp,
        tax_high_usd=tax_high,
        total_low_usd=total_low,
        total_expected_usd=total_exp,
        total_high_usd=total_high,
        common_upsells_to_watch=list(spec.get("common_upsells_to_watch", [])),
        rfq_specific_questions=list(spec.get("rfq_specific_questions", [])),
        notes=notes,
    )


def classify_quote_vs_baseline(quote_total: float, baseline: CostBaseline) -> dict[str, Any]:
    """Compare a shop quote against the computed baseline and return a sanity-check verdict."""
    if baseline.total_expected_usd <= 0:
        return {"flag": "unverified", "label": "No Baseline", "delta_pct": 0.0, "warning": ""}

    delta_pct = round(((quote_total - baseline.total_expected_usd) / baseline.total_expected_usd) * 100.0, 1)

    if quote_total < baseline.total_low_usd * 0.75:
        return {
            "flag": "suspiciously_low",
            "label": "Suspiciously Low",
            "delta_pct": delta_pct,
            "warning": "Quote is >25% below baseline low; verify parts grade, labor scope, and hidden fees.",
        }
    if quote_total <= baseline.total_expected_usd * 0.95:
        return {
            "flag": "great_deal",
            "label": "Great Deal",
            "delta_pct": delta_pct,
            "warning": "",
        }
    if quote_total <= baseline.total_high_usd:
        return {
            "flag": "fair",
            "label": "Fair Price",
            "delta_pct": delta_pct,
            "warning": "",
        }
    if quote_total <= baseline.total_high_usd * 1.25:
        return {
            "flag": "above_market",
            "label": "Above Market",
            "delta_pct": delta_pct,
            "warning": "Quote exceeds typical high baseline; ask for an itemized breakdown.",
        }
    return {
        "flag": "overpriced",
        "label": "Overpriced",
        "delta_pct": delta_pct,
        "warning": "Quote is >25% above baseline high; likely overpriced compared to local norms.",
    }
