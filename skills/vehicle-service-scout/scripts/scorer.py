"""Weighted multi-factor scoring engine for comparing 5 local auto shops."""

from __future__ import annotations

import statistics
from typing import Any

try:
    from .cost_estimator import classify_quote_vs_baseline
    from .models import CostBaseline, ScoringConfig, Session, Shop
except ImportError:
    from cost_estimator import classify_quote_vs_baseline
    from models import CostBaseline, ScoringConfig, Session, Shop

PROFILE_WEIGHTS: dict[str, dict[str, float]] = {
    "balanced": {
        "price": 0.35,
        "reviews": 0.25,
        "bbb": 0.15,
        "distance": 0.15,
        "responsiveness": 0.10,
    },
    "best_price": {
        "price": 0.50,
        "reviews": 0.20,
        "bbb": 0.10,
        "distance": 0.10,
        "responsiveness": 0.10,
    },
    "highest_quality": {
        "price": 0.20,
        "reviews": 0.35,
        "bbb": 0.25,
        "distance": 0.10,
        "responsiveness": 0.10,
    },
    "closest": {
        "price": 0.25,
        "reviews": 0.20,
        "bbb": 0.10,
        "distance": 0.35,
        "responsiveness": 0.10,
    },
}

RESPONSIVENESS_WEIGHT_BY_IMPORTANCE: dict[str, float] = {
    "off": 0.0,
    "low": 0.05,
    "medium": 0.10,
    "high": 0.20,
}

BBB_GRADE_SCORES: dict[str, float] = {
    "A+": 95.0,
    "A": 88.0,
    "A-": 82.0,
    "B+": 75.0,
    "B": 68.0,
    "B-": 60.0,
    "C+": 52.0,
    "C": 45.0,
    "C-": 38.0,
    "D+": 30.0,
    "D": 22.0,
    "D-": 15.0,
    "F": 5.0,
    "NR": 60.0,
}

HIGH_TIER_CERTS = ("ase blue seal", "aaa approved", "repairpal certified")
STANDARD_CERTS = ("ase certified", "napa autocare", "technet", "carfax top-rated")


def resolve_weights(config: ScoringConfig) -> dict[str, float]:
    """Compute normalized weights summing to 1.0, applying responsiveness importance dial."""
    if config.custom_weights:
        raw = {
            k: max(0.0, float(config.custom_weights.get(k, 0.0)))
            for k in ("price", "reviews", "bbb", "distance", "responsiveness")
        }
        total = sum(raw.values())
        if total > 0:
            return {k: round(v / total, 4) for k, v in raw.items()}

    base = dict(PROFILE_WEIGHTS.get(config.profile, PROFILE_WEIGHTS["balanced"]))
    resp_imp = (config.responsiveness_importance or "medium").lower()
    resp_w = RESPONSIVENESS_WEIGHT_BY_IMPORTANCE.get(resp_imp, 0.10)

    other_keys = ("price", "reviews", "bbb", "distance")
    other_sum = sum(base[k] for k in other_keys)
    remaining = max(0.0, 1.0 - resp_w)

    weights: dict[str, float] = {}
    for k in other_keys:
        weights[k] = round((base[k] / other_sum) * remaining, 4) if other_sum > 0 else 0.25
    weights["responsiveness"] = round(resp_w, 4)
    return weights


def score_reviews(shop: Shop) -> dict[str, Any]:
    """Bayesian-smoothed online review score (Google + optional secondary source) + certification bonus."""
    weighted_sum = 0.0
    total_count = 0

    if shop.google_rating is not None and shop.google_rating > 0:
        g_count = max(shop.google_review_count, 1)
        weighted_sum += shop.google_rating * g_count
        total_count += g_count

    if shop.secondary_rating is not None and shop.secondary_rating > 0:
        s_count = max(shop.secondary_review_count, 1)
        weighted_sum += shop.secondary_rating * s_count
        total_count += s_count

    prior_m = 25.0
    prior_c = 4.0
    if total_count > 0:
        raw_avg = weighted_sum / total_count
        bayesian_rating = (total_count * raw_avg + prior_m * prior_c) / (total_count + prior_m)
    else:
        raw_avg = 0.0
        bayesian_rating = 3.5  # Unknown online reputation

    base_score = ((bayesian_rating - 1.0) / 4.0) * 100.0

    # Certification bonus up to +5 points
    cert_bonus = 0.0
    for cert in shop.certifications:
        cl = cert.lower()
        if any(tag in cl for tag in HIGH_TIER_CERTS):
            cert_bonus += 2.5
        elif any(tag in cl for tag in STANDARD_CERTS):
            cert_bonus += 1.5
    cert_bonus = min(cert_bonus, 5.0)

    final_score = round(max(0.0, min(100.0, base_score + cert_bonus)), 1)
    return {
        "score": final_score,
        "raw_average": round(raw_avg, 2) if total_count > 0 else None,
        "bayesian_rating": round(bayesian_rating, 2),
        "total_reviews": total_count,
        "cert_bonus": round(cert_bonus, 1),
    }


def score_bbb(shop: Shop) -> dict[str, Any]:
    """Compute BBB Trust score from letter grade, accreditation, and complaint history."""
    grade = (shop.bbb_grade or "NR").strip().upper()
    base = BBB_GRADE_SCORES.get(grade, 60.0)
    notes: list[str] = []

    if shop.bbb_accredited is True:
        base = min(100.0, base + 5.0)
        notes.append("BBB Accredited")

    unresolved = max(0, int(shop.bbb_unresolved_complaints or 0))
    if unresolved > 0:
        base -= unresolved * 12.0
        notes.append(f"{unresolved} unresolved BBB complaint(s)")

    complaints_3yr = shop.bbb_complaints_3yr
    if complaints_3yr is not None and complaints_3yr > 2:
        penalty = min(20.0, (complaints_3yr - 2) * 2.0)
        base -= penalty
        notes.append(f"{complaints_3yr} BBB complaints in last 3 yrs")

    return {
        "score": round(max(0.0, min(100.0, base)), 1),
        "grade": grade,
        "accredited": shop.bbb_accredited,
        "notes": notes,
    }


def score_distance(shop: Shop, max_distance_miles: float = 15.0) -> float:
    """Smooth distance decay from 100 (<=1 mi) down to 30 at max_distance and 0 past 2x max."""
    if shop.distance_miles is None:
        return 50.0
    d = max(0.0, float(shop.distance_miles))
    limit = max(2.0, float(max_distance_miles))
    if d <= 1.0:
        return 100.0
    if d <= limit:
        ratio = (d - 1.0) / (limit - 1.0)
        return round(100.0 - ratio * 70.0, 1)
    if d <= limit * 2.0:
        ratio = (d - limit) / limit
        return round(30.0 - ratio * 25.0, 1)
    return 0.0


def score_responsiveness(shop: Shop) -> dict[str, Any]:
    """Score shop quote responsiveness and quote transparency."""
    q = shop.quote
    status = q.status

    if status == "replied":
        hours = q.response_hours
        if hours is None or hours <= 24.0:
            score = 100.0
            detail = "Fast reply (<=24h)"
        elif hours <= 48.0:
            score = 85.0
            detail = f"Replied in {hours:.0f}h"
        else:
            score = 70.0
            detail = f"Slow reply ({hours:.0f}h)"
        if not q.is_itemized:
            score = max(0.0, score - 15.0)
            detail += "; non-itemized"
        else:
            detail += "; itemized"
        return {"score": round(score, 1), "detail": detail}

    if status == "public_price":
        return {"score": 85.0, "detail": "Transparent public pricing"}
    if status == "no_response":
        return {"score": 10.0, "detail": "Did not respond to quote request"}
    if status == "declined":
        return {"score": 0.0, "detail": "Declined to quote"}
    if status == "sent":
        return {"score": 65.0, "detail": "Awaiting reply"}
    return {"score": 65.0, "detail": "Quote not yet requested"}


def score_price(
    shop: Shop,
    baseline: CostBaseline | None,
    peer_prices: list[float],
) -> dict[str, Any]:
    """Score quote price against baseline & peer shops with bait-and-switch guardrail."""
    q = shop.quote
    if q.total_usd is None or q.status not in ("replied", "public_price"):
        return {
            "score": None,
            "has_quote": False,
            "baseline_verdict": {"flag": "pending", "label": "Pending Quote", "delta_pct": None, "warning": ""},
        }

    price = float(q.total_usd)
    verdict = (
        classify_quote_vs_baseline(price, baseline)
        if baseline
        else {"flag": "no_baseline", "label": "Quoted", "delta_pct": None, "warning": ""}
    )

    if baseline and baseline.total_expected_usd > 0:
        low = baseline.total_low_usd
        exp = baseline.total_expected_usd
        high = baseline.total_high_usd

        if verdict["flag"] == "suspiciously_low":
            base_score = 76.0  # Capped guardrail so unverified bait-and-switch doesn't blindly win
        elif price <= low:
            base_score = 98.0
        elif price <= exp:
            span = max(exp - low, 1.0)
            base_score = 98.0 - ((price - low) / span) * 13.0  # 98 -> 85
        elif price <= high:
            span = max(high - exp, 1.0)
            base_score = 85.0 - ((price - exp) / span) * 20.0  # 85 -> 65
        elif price <= high * 1.25:
            span = max(high * 0.25, 1.0)
            base_score = 65.0 - ((price - high) / span) * 30.0  # 65 -> 35
        else:
            over_ratio = min((price - high * 1.25) / max(high, 1.0), 1.0)
            base_score = 35.0 - over_ratio * 25.0  # 35 -> 10
    elif peer_prices:
        min_p = min(peer_prices)
        max_p = max(peer_prices)
        if max_p == min_p:
            base_score = 85.0
        else:
            base_score = 95.0 - ((price - min_p) / (max_p - min_p)) * 55.0
    else:
        base_score = 75.0

    # Small peer-relative adjustment (+/- 8 pts) when multiple quotes exist
    if len(peer_prices) >= 2 and verdict["flag"] != "suspiciously_low":
        med = statistics.median(peer_prices)
        if med > 0:
            rel = (med - price) / med  # positive if cheaper than median
            adj = max(-8.0, min(8.0, rel * 35.0))
            base_score += adj

    return {
        "score": round(max(0.0, min(100.0, base_score)), 1),
        "has_quote": True,
        "baseline_verdict": verdict,
    }


def score_session(session: Session, config: ScoringConfig | None = None) -> dict[str, Any]:
    """Score and rank all shops in a session, producing transparent sub-scores and callouts."""
    cfg = config or session.scoring_config
    weights = resolve_weights(cfg)
    peer_prices = [
        float(s.quote.total_usd)
        for s in session.shops
        if s.quote.total_usd is not None and s.quote.status in ("replied", "public_price")
    ]

    entries: list[dict[str, Any]] = []
    for shop in session.shops:
        p_info = score_price(shop, session.baseline, peer_prices)
        r_info = score_reviews(shop)
        b_info = score_bbb(shop)
        d_score = score_distance(shop, cfg.max_distance_miles)
        resp_info = score_responsiveness(shop)

        # Quality-only composite (used for pre-quote ranking and Highest Quality badge)
        quality_w_sum = weights["reviews"] + weights["bbb"] + weights["distance"] + weights["responsiveness"]
        if quality_w_sum > 0:
            quality_composite = (
                r_info["score"] * weights["reviews"]
                + b_info["score"] * weights["bbb"]
                + d_score * weights["distance"]
                + resp_info["score"] * weights["responsiveness"]
            ) / quality_w_sum
        else:
            quality_composite = r_info["score"]

        if p_info["has_quote"] and p_info["score"] is not None:
            composite = (
                p_info["score"] * weights["price"]
                + r_info["score"] * weights["reviews"]
                + b_info["score"] * weights["bbb"]
                + d_score * weights["distance"]
                + resp_info["score"] * weights["responsiveness"]
            )
        else:
            # Unquoted shops get their quality score penalized slightly so quoted shops lead once quotes arrive
            composite = quality_composite * 0.80 if peer_prices else quality_composite

        warnings: list[str] = []
        if p_info["baseline_verdict"].get("warning"):
            warnings.append(p_info["baseline_verdict"]["warning"])
        if shop.bbb_unresolved_complaints > 0:
            warnings.append(f"{shop.bbb_unresolved_complaints} unresolved BBB complaint(s)")
        if shop.quote.status == "no_response":
            warnings.append("No response to quote request")
        if shop.distance_miles is not None and shop.distance_miles > cfg.max_distance_miles:
            warnings.append(f"Outside {cfg.max_distance_miles:.0f} mi target radius ({shop.distance_miles:.1f} mi)")

        entries.append(
            {
                "shop_id": shop.shop_id,
                "name": shop.name,
                "shop_type": shop.shop_type,
                "distance_miles": shop.distance_miles,
                "quote_status": shop.quote.status,
                "quote_total_usd": shop.quote.total_usd,
                "has_quote": p_info["has_quote"],
                "baseline_verdict": p_info["baseline_verdict"],
                "composite_score": round(composite, 1),
                "quality_score": round(quality_composite, 1),
                "subscores": {
                    "price": p_info["score"],
                    "reviews": r_info["score"],
                    "bbb": b_info["score"],
                    "distance": d_score,
                    "responsiveness": resp_info["score"],
                },
                "details": {
                    "reviews": r_info,
                    "bbb": b_info,
                    "responsiveness": resp_info,
                },
                "warnings": warnings,
            }
        )

    # Sort: if any shop has a quote, quoted shops rank before pending/no_response unless clearly terrible;
    # within each group, sort by composite_score descending.
    entries.sort(
        key=lambda e: (1 if (peer_prices and e["has_quote"]) else 0, e["composite_score"]),
        reverse=True,
    )
    for idx, entry in enumerate(entries, start=1):
        entry["rank"] = idx

    # Callout winners
    quoted_entries = [e for e in entries if e["has_quote"] and e["quote_total_usd"] is not None]
    best_overall = entries[0] if entries else None
    best_price = (
        min(
            quoted_entries,
            key=lambda e: (
                1 if e["baseline_verdict"].get("flag") == "suspiciously_low" else 0,
                e["quote_total_usd"],
            ),
        )
        if quoted_entries
        else None
    )
    highest_quality = max(entries, key=lambda e: (e["subscores"]["reviews"] * 0.65 + e["subscores"]["bbb"] * 0.35)) if entries else None
    with_distance = [e for e in entries if e["distance_miles"] is not None]
    closest = min(with_distance, key=lambda e: e["distance_miles"]) if with_distance else None

    return {
        "session_id": session.session_id,
        "profile": cfg.profile,
        "responsiveness_importance": cfg.responsiveness_importance,
        "max_distance_miles": cfg.max_distance_miles,
        "weights": weights,
        "quoted_shop_count": len(quoted_entries),
        "total_shop_count": len(entries),
        "rankings": entries,
        "winners": {
            "best_overall": best_overall["shop_id"] if best_overall else None,
            "best_price": best_price["shop_id"] if best_price else None,
            "highest_quality": highest_quality["shop_id"] if highest_quality else None,
            "closest": closest["shop_id"] if closest else None,
        },
    }
