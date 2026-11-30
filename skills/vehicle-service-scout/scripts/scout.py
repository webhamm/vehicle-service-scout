#!/usr/bin/env python3
"""Vehicle Service Scout CLI — runnable locally or from OpenClaw ({baseDir}/scripts/scout.py)."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

# Support direct script invocation (`python3 scripts/scout.py`) and package import
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))


def _load_dotenv_files(paths: list[Path] | None = None) -> None:
    """Load KEY=VALUE pairs from local .env files without overriding existing environment variables."""
    candidates = paths or [
        Path.cwd() / ".env",
        Path.home() / ".vehicle-service-scout" / ".env",
        Path.home() / ".openclaw" / ".env",
    ]
    for env_path in candidates:
        try:
            if not env_path.is_file():
                continue
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[7:].strip()
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                    value = value[1:-1]
                if key and key not in os.environ:
                    os.environ[key] = value
        except OSError:
            continue

from cost_estimator import (  # noqa: E402
    estimate_baseline,
    infer_cost_tier_from_location,
    list_catalog_services,
    load_service_catalog,
)
from disclaimer import DISCLAIMER_SHORT  # noqa: E402
from discovery import discover_shops  # noqa: E402
from geo import estimate_driving_miles, geocode_query  # noqa: E402
from models import (  # noqa: E402
    Location,
    ScoringConfig,
    ServiceScope,
    Session,
    SessionStore,
    Shop,
    VALID_QUOTE_STATUSES,
    Vehicle,
    utc_now_iso,
)
from nhtsa import decode_vin, fetch_complaint_summary, fetch_recalls  # noqa: E402
from report_generator import generate_html, generate_markdown  # noqa: E402
from rfq_generator import generate_rfqs_for_session, parse_reply_text  # noqa: E402
from scorer import PROFILE_WEIGHTS, RESPONSIVENESS_WEIGHT_BY_IMPORTANCE, score_session  # noqa: E402
from web_enricher import enrich_shop_from_website  # noqa: E402


def _parse_bool(val: str | None) -> bool | None:
    if val is None:
        return None
    lower = val.strip().lower()
    if lower in ("true", "yes", "1", "y"):
        return True
    if lower in ("false", "no", "0", "n"):
        return False
    raise argparse.ArgumentTypeError(f"Expected true/false, got '{val}'")


def _split_csv(val: str | None) -> list[str]:
    if not val:
        return []
    return [item.strip() for item in val.split(",") if item.strip()]


def _emit(payload: Any, as_json: bool, human_text: str = "") -> None:
    if as_json:
        print(json.dumps(payload, indent=2, default=str))
    elif human_text:
        print(human_text)
    else:
        print(json.dumps(payload, indent=2, default=str))


def cmd_catalog(args: argparse.Namespace) -> int:
    rows = list_catalog_services()
    if args.json:
        _emit(rows, True)
        return 0
    lines = ["Available Service Catalog Keys:"]
    for r in rows:
        fees = ", ".join(r["environmental_fees"]) or "none"
        lines.append(
            f"  - {r['key']:<28} [{r['category']:<10}] {r['title']} "
            f"(~{r['labor_hours_expected']}h labor, ~${r['parts_retail_expected_usd']:.0f} retail parts, env: {fees})"
        )
    print("\n".join(lines))
    return 0


def cmd_decode_vin(args: argparse.Namespace) -> int:
    res = decode_vin(args.vin)
    if args.json:
        _emit(res, True)
        return 0 if res.get("ok") else 1
    if not res.get("ok"):
        print(f"Error: {res.get('error')}", file=sys.stderr)
        return 1
    print(
        f"VIN {res['vin']}: {res.get('year')} {res.get('make')} {res.get('model')} "
        f"{res.get('trim') or ''} ({res.get('engine') or 'engine n/a'}) — {res.get('drive_type') or ''}".strip()
    )
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    catalog = load_service_catalog().get("services", {})
    cat_key = args.catalog_key if args.catalog_key in catalog else "custom_service"
    title = args.title or catalog[cat_key]["title"]

    cost_tier = args.cost_tier or infer_cost_tier_from_location(args.location)
    lat, lon = args.lat, args.lon
    if lat is None and lon is None and not args.no_geocode:
        coords = geocode_query(args.location)
        if coords:
            lat, lon = coords

    vehicle = Vehicle(
        year=args.year,
        make=args.make.strip(),
        model=args.model.strip(),
        trim=(args.trim or "").strip(),
        engine=(args.engine or "").strip(),
        mileage=args.mileage,
        vin=(args.vin or "").strip().upper(),
    )
    location = Location(
        query=args.location.strip(),
        lat=lat,
        lon=lon,
        cost_tier=cost_tier,
        sales_tax_rate=args.tax_rate,
    )
    service = ServiceScope(
        mode=args.mode,
        catalog_key=cat_key,
        title=title,
        symptoms=_split_csv(args.symptoms),
        obd_codes=[c.upper() for c in _split_csv(args.obd_codes)],
        safety_flags=_split_csv(args.safety_flags),
        likely_causes=_split_csv(args.likely_causes),
        scope_notes=args.scope_notes or "",
        oem_parts_preferred=bool(args.oem_parts),
    )

    session_id = args.session_id or store.generate_session_id(vehicle, cat_key)
    now = utc_now_iso()
    session = Session(
        session_id=session_id,
        created_at=now,
        updated_at=now,
        vehicle=vehicle,
        location=location,
        service=service,
        target_shop_count=args.target_shops,
        scoring_config=ScoringConfig(
            profile=args.profile,
            responsiveness_importance=args.responsiveness,
            max_distance_miles=args.max_distance,
        ),
    )
    path = store.save(session)
    _emit(
        {"session_id": session.session_id, "path": str(path), "session": session.to_dict()},
        args.json,
        f"Created session: {session.session_id}\n"
        f"Vehicle: {vehicle.full_description()} | Location: {location.query} (cost tier: {location.cost_tier})\n"
        f"Service: [{service.mode}] {service.title} (catalog: {service.catalog_key})\n"
        f"Saved to: {path}",
    )
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    items = store.list_sessions()
    if args.json:
        _emit(items, True)
        return 0
    if not items:
        print("No sessions found.")
        return 0
    for it in items:
        print(
            f"{it['session_id']} | {it['vehicle']} | [{it['mode']}] {it['service']} "
            f"| shops: {it['shop_count']} | updated: {it['updated_at']}"
        )
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    _emit(session.to_dict(), True)
    return 0


def cmd_recalls(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    v = session.vehicle

    rec_res = fetch_recalls(v.make, v.model, v.year)
    keywords = session.service.symptoms + session.service.likely_causes + [session.service.title]
    comp_res = fetch_complaint_summary(v.make, v.model, v.year, symptom_keywords=keywords)

    if rec_res.get("ok"):
        v.open_recalls = rec_res["recalls"]
    if comp_res.get("ok"):
        v.complaint_highlights = comp_res["top_components"]
    store.save(session)

    payload = {
        "session_id": session.session_id,
        "vehicle": v.summary(),
        "recalls_ok": rec_res.get("ok", False),
        "recalls_error": rec_res.get("error", ""),
        "recall_count": len(v.open_recalls),
        "recalls": [asdict(r) for r in v.open_recalls],
        "complaints_ok": comp_res.get("ok", False),
        "total_complaints": comp_res.get("total_complaints", 0),
        "top_components": comp_res.get("top_components", []),
        "symptom_matches": comp_res.get("symptom_matches", []),
    }

    lines = [f"NHTSA Check for {v.summary()}:"]
    if not rec_res.get("ok"):
        lines.append(f"  Recalls lookup error: {rec_res.get('error')}")
    elif not v.open_recalls:
        lines.append("  Open Safety Recalls: None listed for this Year/Make/Model.")
    else:
        lines.append(f"  Open Safety Recalls ({len(v.open_recalls)} found — dealership recall repairs are FREE):")
        for r in v.open_recalls[:8]:
            lines.append(f"    - [{r.campaign_number}] {r.component}: {r.summary[:160]}")
    if comp_res.get("ok") and comp_res.get("top_components"):
        top_str = ", ".join(f"{c['component']} ({c['count']})" for c in comp_res["top_components"][:5])
        lines.append(f"  NHTSA Owner Complaints ({comp_res['total_complaints']} total): {top_str}")

    _emit(payload, args.json, "\n".join(lines))
    return 0


def cmd_estimate(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)

    baseline = estimate_baseline(
        args.catalog_key or session.service.catalog_key,
        mode=session.service.mode,
        cost_tier=args.cost_tier or session.location.cost_tier,
        shop_type=args.shop_type,
        parts_retail_low=args.parts_low,
        parts_retail_expected=args.parts_expected,
        parts_retail_high=args.parts_high,
        parts_markup_factor=args.parts_markup,
        labor_hours_low=args.labor_hours_low,
        labor_hours_expected=args.labor_hours,
        labor_hours_high=args.labor_hours_high,
        labor_rate_usd=args.labor_rate,
        shop_supplies_pct=args.supplies_pct,
        environmental_fee_override_usd=args.env_fees,
        diagnostic_fee_usd=args.diagnostic_fee,
        sales_tax_rate=args.tax_rate if args.tax_rate is not None else session.location.sales_tax_rate,
        tax_on_labor=args.tax_on_labor,
        oem_parts_preferred=session.service.oem_parts_preferred,
        notes=args.notes or "",
    )
    session.baseline = baseline
    store.save(session)

    lines = [
        f"Baseline Cost Estimate for {session.service.title} ({session.vehicle.summary()}):",
        f"  Shop tier: {baseline.shop_type} ({baseline.cost_tier} market @ ${baseline.labor_rate_usd:.0f}/hr)",
        f"  Parts (incl. {baseline.parts_markup_factor:.2f}x markup): ${baseline.parts_shop_low_usd:.2f} – ${baseline.parts_shop_high_usd:.2f} (expected ${baseline.parts_shop_expected_usd:.2f})",
        f"  Labor ({baseline.labor_hours_low:.1f}–{baseline.labor_hours_high:.1f} hrs): ${baseline.labor_low_usd:.2f} – ${baseline.labor_high_usd:.2f} (expected ${baseline.labor_expected_usd:.2f})",
        f"  Shop Supplies: ${baseline.shop_supplies_usd:.2f} | Environmental Fees: ${baseline.environmental_fees_usd:.2f}",
        f"  Sales Tax ({baseline.sales_tax_rate*100:.1f}%): ${baseline.tax_expected_usd:.2f}",
    ]
    if baseline.diagnostic_fee_usd > 0:
        lines.append(f"  Diagnostic Fee: ${baseline.diagnostic_fee_usd:.2f} (included in High estimate; often waived with repair)")
    lines.append(
        f"  => Fair Total Range: ${baseline.total_low_usd:.2f} – ${baseline.total_high_usd:.2f} "
        f"(Expected: ${baseline.total_expected_usd:.2f})"
    )
    lines.append("")
    lines.append(f"  ⚠ {DISCLAIMER_SHORT}")
    _emit(asdict(baseline), args.json, "\n".join(lines))
    return 0


def cmd_discover(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    res = discover_shops(
        session,
        limit=args.limit,
        radius_miles=args.radius,
        api_key=args.google_api_key,
    )
    saved_count = 0
    if args.save and res.get("shops"):
        session.shops.extend(res["shops"])
        saved_count = len(res["shops"])
        store.save(session)

    payload = {
        "session_id": session.session_id,
        "mode": res["mode"],
        "ok": res.get("ok", False),
        "saved_count": saved_count,
        "message": res.get("message", ""),
        "error": res.get("error", ""),
        "suggested_queries": res.get("suggested_queries", []),
        "shops": [asdict(s) for s in res.get("shops", [])],
    }

    lines = [f"Discovery mode: {res['mode']}"]
    if res.get("message"):
        lines.append(res["message"])
    if res.get("error"):
        lines.append(f"Error: {res['error']}")
    for q in res.get("suggested_queries", []):
        lines.append(f"  Search query: {q}")
    for s in res.get("shops", []):
        d_str = f"{s.distance_miles:.1f} mi" if s.distance_miles is not None else "dist n/a"
        r_str = f"{s.google_rating:.1f}★ ({s.google_review_count})" if s.google_rating else "no rating"
        lines.append(f"  - [{s.shop_id}] {s.name} ({s.shop_type}) | {r_str} | {d_str} | {s.website or s.phone}")
    if saved_count:
        lines.append(f"Saved {saved_count} shop(s) to session {session.session_id}.")
    _emit(payload, args.json, "\n".join(lines))
    return 0


def cmd_enrich_shops(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    targets = [session.get_shop(args.shop_id)] if args.shop_id else session.shops
    results = [
        enrich_shop_from_website(
            sh,
            fallback_location=session.location.query,
            max_subpages=args.max_subpages,
        )
        for sh in targets
    ]
    if args.save:
        store.save(session)

    lines = [f"Enriched {len(results)} shop(s):"]
    for r in results:
        ext = r.get("extracted", {})
        lines.append(f"  - [{r['shop_id']}] {r['name']} (website: {r['website_status']})")
        if ext.get("emails"):
            lines.append(f"      Emails: {', '.join(ext['emails'])}")
        if ext.get("contact_form_url"):
            lines.append(f"      Form URL: {ext['contact_form_url']}")
        if ext.get("certifications"):
            lines.append(f"      Certifications: {', '.join(ext['certifications'])}")
        if ext.get("warranty_months"):
            lines.append(f"      Warranty: {ext['warranty_months']} mo / {ext.get('warranty_miles') or '?'} mi")
        rq = r.get("research_queries", {})
        lines.append(f"      BBB Search: {rq.get('bbb_query', '')}")
        lines.append(f"      2nd Reviews Search: {rq.get('secondary_reviews_query', '')}")
    _emit({"session_id": session.session_id, "results": results}, args.json, "\n".join(lines))
    return 0


def cmd_add_shop(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)

    distance = args.distance
    lat, lon = args.lat, args.lon
    if distance is None and lat is not None and lon is not None and session.location.lat is not None and session.location.lon is not None:
        distance = estimate_driving_miles(session.location.lat, session.location.lon, lat, lon)

    shop = Shop(
        shop_id=args.shop_id or session.next_shop_id(args.name),
        name=args.name.strip(),
        shop_type=args.shop_type,
        address=(args.address or "").strip(),
        phone=(args.phone or "").strip(),
        email=(args.email or "").strip(),
        contact_form_url=(args.contact_form_url or "").strip(),
        website=(args.website or "").strip(),
        distance_miles=distance,
        lat=lat,
        lon=lon,
        google_rating=args.google_rating,
        google_review_count=args.google_reviews or 0,
        secondary_source=(args.secondary_source or "").strip(),
        secondary_rating=args.secondary_rating,
        secondary_review_count=args.secondary_reviews or 0,
        bbb_grade=(args.bbb_grade or "NR").strip().upper(),
        bbb_accredited=args.bbb_accredited,
        bbb_complaints_3yr=args.bbb_complaints,
        bbb_unresolved_complaints=args.bbb_unresolved or 0,
        bbb_profile_url=(args.bbb_url or "").strip(),
        certifications=_split_csv(args.certifications),
        warranty_months=args.warranty_months,
        warranty_miles=args.warranty_miles,
        notes=(args.notes or "").strip(),
    )
    session.shops.append(shop)
    store.save(session)
    _emit(
        asdict(shop),
        args.json,
        f"Added shop [{shop.shop_id}] {shop.name} ({len(session.shops)}/{session.target_shop_count} shops in session).",
    )
    return 0


def cmd_update_shop(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    shop = session.get_shop(args.shop_id)

    simple_fields = {
        "name": args.name,
        "shop_type": args.shop_type,
        "address": args.address,
        "phone": args.phone,
        "email": args.email,
        "contact_form_url": args.contact_form_url,
        "website": args.website,
        "distance_miles": args.distance,
        "google_rating": args.google_rating,
        "google_review_count": args.google_reviews,
        "secondary_source": args.secondary_source,
        "secondary_rating": args.secondary_rating,
        "secondary_review_count": args.secondary_reviews,
        "bbb_accredited": args.bbb_accredited,
        "bbb_complaints_3yr": args.bbb_complaints,
        "bbb_unresolved_complaints": args.bbb_unresolved,
        "bbb_profile_url": args.bbb_url,
        "warranty_months": args.warranty_months,
        "warranty_miles": args.warranty_miles,
        "notes": args.notes,
    }
    for attr, val in simple_fields.items():
        if val is not None:
            setattr(shop, attr, val)
    if args.bbb_grade is not None:
        shop.bbb_grade = args.bbb_grade.strip().upper()
    if args.certifications is not None:
        for cert in _split_csv(args.certifications):
            if cert not in shop.certifications:
                shop.certifications.append(cert)

    store.save(session)
    _emit(asdict(shop), args.json, f"Updated shop [{shop.shop_id}] {shop.name}.")
    return 0


def cmd_draft_rfqs(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    drafts = generate_rfqs_for_session(
        session,
        customer_name=args.customer_name,
        customer_phone=args.customer_phone or "",
        customer_email=args.customer_email or "",
        follow_up=args.follow_up,
        mark_drafted=not args.dry_run,
    )
    if not args.dry_run:
        store.save(session)

    if args.json:
        _emit({"session_id": session.session_id, "draft_count": len(drafts), "drafts": drafts}, True)
        return 0

    if not drafts:
        print("No shops require an RFQ draft right now.")
        return 0

    chunks = []
    for d in drafts:
        chunks.append("=" * 68)
        chunks.append(f"SHOP: {d['shop_name']} [{d['shop_id']}]")
        chunks.append(f"TO:   {d['to_email'] or d['contact_form_url'] or d['phone'] or '(look up contact)'}")
        chunks.append(f"SUBJ: {d['subject']}")
        if d["mailto_url"]:
            chunks.append(f"MAILTO: {d['mailto_url']}")
        chunks.append("\n--- EMAIL DRAFT ---\n" + d["email_body"])
        chunks.append("\n--- SHORT WEB FORM VERSION ---\n" + d["web_form_body"])
    print("\n".join(chunks))
    return 0


def cmd_mark_status(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    shop = session.get_shop(args.shop_id)
    if args.status not in VALID_QUOTE_STATUSES:
        print(f"Invalid status '{args.status}'. Choose from: {sorted(VALID_QUOTE_STATUSES)}", file=sys.stderr)
        return 1
    shop.quote.status = args.status
    if args.status == "sent" and not shop.quote.sent_at:
        shop.quote.sent_at = utc_now_iso()
    store.save(session)
    _emit(asdict(shop.quote), args.json, f"Marked [{shop.shop_id}] {shop.name} status -> {args.status}")
    return 0


def cmd_record_quote(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    shop = session.get_shop(args.shop_id)

    reply_text = args.reply_text or ""
    if args.reply_file:
        reply_text = Path(args.reply_file).read_text(encoding="utf-8")

    parsed = parse_reply_text(reply_text) if reply_text else {}

    q = shop.quote
    q.status = args.status
    q.replied_at = utc_now_iso()
    if reply_text:
        q.raw_reply = reply_text

    def _pick(explicit: Any, key: str) -> Any:
        return explicit if explicit is not None else parsed.get(key)

    q.parts_usd = _pick(args.parts, "parts_usd")
    q.labor_usd = _pick(args.labor, "labor_usd")
    q.environmental_fees_usd = _pick(args.env_fees, "environmental_fees_usd")
    q.shop_supplies_usd = _pick(args.supplies, "shop_supplies_usd")
    q.diagnostic_fee_usd = _pick(args.diagnostic_fee, "diagnostic_fee_usd")
    q.diagnostic_fee_waived = _pick(args.diagnostic_waived, "diagnostic_fee_waived")
    q.tax_usd = _pick(args.tax, "tax_usd")
    q.total_usd = _pick(args.total, "total_usd")

    if q.total_usd is None and (q.parts_usd is not None or q.labor_usd is not None):
        q.total_usd = round(
            (q.parts_usd or 0.0)
            + (q.labor_usd or 0.0)
            + (q.environmental_fees_usd or 0.0)
            + (q.shop_supplies_usd or 0.0)
            + (q.tax_usd or 0.0),
            2,
        )

    if args.itemized is not None:
        q.is_itemized = args.itemized
    elif parsed.get("is_itemized") or (q.parts_usd is not None and q.labor_usd is not None):
        q.is_itemized = True

    if args.response_hours is not None:
        q.response_hours = args.response_hours
    if args.parts_tier:
        q.parts_tier = args.parts_tier
    elif parsed.get("parts_tier"):
        q.parts_tier = parsed["parts_tier"]
    if args.availability:
        q.earliest_availability = args.availability

    if args.warranty_months is not None:
        shop.warranty_months = args.warranty_months
    elif parsed.get("warranty_months") is not None and shop.warranty_months is None:
        shop.warranty_months = parsed["warranty_months"]
    if args.warranty_miles is not None:
        shop.warranty_miles = args.warranty_miles
    elif parsed.get("warranty_miles") is not None and shop.warranty_miles is None:
        shop.warranty_miles = parsed["warranty_miles"]

    store.save(session)
    _emit(
        {"shop_id": shop.shop_id, "quote": asdict(q), "parsed_from_text": bool(reply_text)},
        args.json,
        f"Recorded quote for [{shop.shop_id}] {shop.name}: "
        f"${q.total_usd:,.2f}" if q.total_usd is not None else f"Updated quote record for [{shop.shop_id}] {shop.name} (total unset).",
    )
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)

    cfg = ScoringConfig(
        profile=args.profile or session.scoring_config.profile,
        responsiveness_importance=args.responsiveness or session.scoring_config.responsiveness_importance,
        max_distance_miles=args.max_distance if args.max_distance is not None else session.scoring_config.max_distance_miles,
    )
    if any(
        x is not None
        for x in (args.weight_price, args.weight_reviews, args.weight_bbb, args.weight_distance, args.weight_responsiveness)
    ):
        cfg.custom_weights = {
            "price": args.weight_price if args.weight_price is not None else 0.35,
            "reviews": args.weight_reviews if args.weight_reviews is not None else 0.25,
            "bbb": args.weight_bbb if args.weight_bbb is not None else 0.15,
            "distance": args.weight_distance if args.weight_distance is not None else 0.15,
            "responsiveness": args.weight_responsiveness if args.weight_responsiveness is not None else 0.10,
        }

    session.scoring_config = cfg
    store.save(session)
    scored = score_session(session, cfg)

    if args.json:
        _emit(scored, True)
        return 0

    w = scored["weights"]
    lines = [
        f"Rankings for {session.session_id} (profile={cfg.profile}, responsiveness={cfg.responsiveness_importance}):",
        f"Weights: price={w['price']:.0%}, reviews={w['reviews']:.0%}, bbb={w['bbb']:.0%}, distance={w['distance']:.0%}, responsiveness={w['responsiveness']:.0%}",
    ]
    for e in scored["rankings"]:
        p_str = f"${e['quote_total_usd']:,.2f}" if e["quote_total_usd"] is not None else "Pending"
        d_str = f"{e['distance_miles']:.1f} mi" if e["distance_miles"] is not None else "n/a"
        lines.append(
            f"  #{e['rank']} {e['name']:<28} | Score: {e['composite_score']:5.1f} | "
            f"Quote: {p_str:<10} ({e['baseline_verdict']['label']}) | Dist: {d_str:<8} | Status: {e['quote_status']}"
        )
        for warn in e["warnings"]:
            lines.append(f"       ⚠ {warn}")
    print("\n".join(lines))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    store = SessionStore(args.data_dir)
    session = store.load(args.session_id)
    scored = score_session(session)

    md_text = generate_markdown(session, scored, customer_name=args.customer_name)
    html_text = generate_html(session, scored, customer_name=args.customer_name)

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "report.md"
    html_path = out_dir / "report.html"
    md_path.write_text(md_text, encoding="utf-8")
    html_path.write_text(html_text, encoding="utf-8")

    if args.open:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        try:
            subprocess.Popen([opener, str(html_path)])
        except OSError:
            pass

    if args.json:
        _emit(
            {
                "session_id": session.session_id,
                "markdown_path": str(md_path),
                "html_path": str(html_path),
                "scored": scored,
            },
            True,
        )
    elif args.print_markdown:
        print(md_text)
    else:
        print(f"Generated reports:\n  Markdown: {md_path}\n  HTML:     {html_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vehicle-scout",
        description="Vehicle Service Scout — diagnose issues, estimate baseline repair costs, and compare 5 local auto shops.",
        epilog=DISCLAIMER_SHORT,
    )
    parser.add_argument("--data-dir", default=None, help="Override session storage directory")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")

    sub = parser.add_subparsers(dest="command", required=True)

    # catalog
    p_cat = sub.add_parser("catalog", help="List built-in routine & repair service catalog keys")
    p_cat.set_defaults(func=cmd_catalog)

    # decode-vin
    p_vin = sub.add_parser("decode-vin", help="Decode a 17-character VIN using free NHTSA vPIC API")
    p_vin.add_argument("vin")
    p_vin.set_defaults(func=cmd_decode_vin)

    # init
    p_init = sub.add_parser("init", help="Initialize a new vehicle service comparison session")
    p_init.add_argument("--year", type=int, required=True)
    p_init.add_argument("--make", required=True)
    p_init.add_argument("--model", required=True)
    p_init.add_argument("--trim", default="")
    p_init.add_argument("--engine", default="")
    p_init.add_argument("--mileage", type=int, default=None)
    p_init.add_argument("--vin", default="")
    p_init.add_argument("--location", required=True, help="ZIP code or City, State")
    p_init.add_argument("--lat", type=float, default=None)
    p_init.add_argument("--lon", type=float, default=None)
    p_init.add_argument("--no-geocode", action="store_true", help="Skip network geocoding on init")
    p_init.add_argument("--cost-tier", choices=["low", "medium", "high", "very_high"], default=None)
    p_init.add_argument("--tax-rate", type=float, default=None)
    p_init.add_argument("--mode", choices=["routine", "diagnostic"], default="routine")
    p_init.add_argument("--catalog-key", default="custom_service")
    p_init.add_argument("--title", default=None)
    p_init.add_argument("--symptoms", default="", help="Comma-separated symptoms (for diagnostic mode)")
    p_init.add_argument("--obd-codes", default="", help="Comma-separated OBD-II trouble codes")
    p_init.add_argument("--safety-flags", default="", help="Comma-separated safety red flags")
    p_init.add_argument("--likely-causes", default="", help="Comma-separated likely causes")
    p_init.add_argument("--scope-notes", default="")
    p_init.add_argument("--oem-parts", action="store_true")
    p_init.add_argument("--target-shops", type=int, default=5)
    p_init.add_argument("--profile", choices=list(PROFILE_WEIGHTS.keys()), default="balanced")
    p_init.add_argument("--responsiveness", choices=list(RESPONSIVENESS_WEIGHT_BY_IMPORTANCE.keys()), default="medium")
    p_init.add_argument("--max-distance", type=float, default=15.0)
    p_init.add_argument("--session-id", default=None)
    p_init.set_defaults(func=cmd_init)

    # list / show
    p_list = sub.add_parser("list", help="List saved comparison sessions")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Print full session JSON")
    p_show.add_argument("session_id")
    p_show.set_defaults(func=cmd_show)

    # recalls
    p_rec = sub.add_parser("recalls", help="Fetch free NHTSA open recalls & complaint summary")
    p_rec.add_argument("session_id")
    p_rec.set_defaults(func=cmd_recalls)

    # estimate
    p_est = sub.add_parser("estimate", help="Compute baseline parts + labor + environmental fees cost")
    p_est.add_argument("session_id")
    p_est.add_argument("--catalog-key", default=None)
    p_est.add_argument("--cost-tier", choices=["low", "medium", "high", "very_high"], default=None)
    p_est.add_argument("--shop-type", choices=["independent", "chain", "specialist", "dealership"], default="independent")
    p_est.add_argument("--parts-low", type=float, default=None)
    p_est.add_argument("--parts-expected", type=float, default=None)
    p_est.add_argument("--parts-high", type=float, default=None)
    p_est.add_argument("--parts-markup", type=float, default=None)
    p_est.add_argument("--labor-hours-low", type=float, default=None)
    p_est.add_argument("--labor-hours", type=float, default=None)
    p_est.add_argument("--labor-hours-high", type=float, default=None)
    p_est.add_argument("--labor-rate", type=float, default=None)
    p_est.add_argument("--supplies-pct", type=float, default=None)
    p_est.add_argument("--env-fees", type=float, default=None)
    p_est.add_argument("--diagnostic-fee", type=float, default=None)
    p_est.add_argument("--tax-rate", type=float, default=None)
    p_est.add_argument("--tax-on-labor", action="store_true")
    p_est.add_argument("--notes", default="")
    p_est.set_defaults(func=cmd_estimate)

    # discover
    p_disc = sub.add_parser("discover", help="Discover nearby shops via Google Places API (New) or emit web search queries")
    p_disc.add_argument("session_id")
    p_disc.add_argument("--limit", type=int, default=5)
    p_disc.add_argument("--radius", type=float, default=None)
    p_disc.add_argument("--google-api-key", default=None)
    p_disc.add_argument("--save", action="store_true", help="Save discovered shops into the session")
    p_disc.set_defaults(func=cmd_discover)

    # enrich-shops
    p_enr = sub.add_parser("enrich-shops", help="Scan shop websites for emails/forms/certs/warranty and output BBB search queries")
    p_enr.add_argument("session_id")
    p_enr.add_argument("--shop-id", default=None)
    p_enr.add_argument("--max-subpages", type=int, default=2)
    p_enr.add_argument("--save", action="store_true", help="Persist extracted metadata into session")
    p_enr.set_defaults(func=cmd_enrich_shops)

    # add-shop
    p_add = sub.add_parser("add-shop", help="Manually add a candidate auto shop to a session")
    p_add.add_argument("session_id")
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--shop-id", default=None)
    p_add.add_argument("--shop-type", choices=["independent", "chain", "specialist", "dealership"], default="independent")
    p_add.add_argument("--address", default="")
    p_add.add_argument("--phone", default="")
    p_add.add_argument("--email", default="")
    p_add.add_argument("--contact-form-url", default="")
    p_add.add_argument("--website", default="")
    p_add.add_argument("--distance", type=float, default=None)
    p_add.add_argument("--lat", type=float, default=None)
    p_add.add_argument("--lon", type=float, default=None)
    p_add.add_argument("--google-rating", type=float, default=None)
    p_add.add_argument("--google-reviews", type=int, default=0)
    p_add.add_argument("--secondary-source", default="")
    p_add.add_argument("--secondary-rating", type=float, default=None)
    p_add.add_argument("--secondary-reviews", type=int, default=0)
    p_add.add_argument("--bbb-grade", default="NR")
    p_add.add_argument("--bbb-accredited", type=_parse_bool, default=None)
    p_add.add_argument("--bbb-complaints", type=int, default=None)
    p_add.add_argument("--bbb-unresolved", type=int, default=0)
    p_add.add_argument("--bbb-url", default="")
    p_add.add_argument("--certifications", default="")
    p_add.add_argument("--warranty-months", type=int, default=None)
    p_add.add_argument("--warranty-miles", type=int, default=None)
    p_add.add_argument("--notes", default="")
    p_add.set_defaults(func=cmd_add_shop)

    # update-shop
    p_upd = sub.add_parser("update-shop", help="Update a shop's reviews, BBB info, contact details, or certs")
    p_upd.add_argument("session_id")
    p_upd.add_argument("shop_id")
    p_upd.add_argument("--name", default=None)
    p_upd.add_argument("--shop-type", choices=["independent", "chain", "specialist", "dealership"], default=None)
    p_upd.add_argument("--address", default=None)
    p_upd.add_argument("--phone", default=None)
    p_upd.add_argument("--email", default=None)
    p_upd.add_argument("--contact-form-url", default=None)
    p_upd.add_argument("--website", default=None)
    p_upd.add_argument("--distance", type=float, default=None)
    p_upd.add_argument("--google-rating", type=float, default=None)
    p_upd.add_argument("--google-reviews", type=int, default=None)
    p_upd.add_argument("--secondary-source", default=None)
    p_upd.add_argument("--secondary-rating", type=float, default=None)
    p_upd.add_argument("--secondary-reviews", type=int, default=None)
    p_upd.add_argument("--bbb-grade", default=None)
    p_upd.add_argument("--bbb-accredited", type=_parse_bool, default=None)
    p_upd.add_argument("--bbb-complaints", type=int, default=None)
    p_upd.add_argument("--bbb-unresolved", type=int, default=None)
    p_upd.add_argument("--bbb-url", default=None)
    p_upd.add_argument("--certifications", default=None)
    p_upd.add_argument("--warranty-months", type=int, default=None)
    p_upd.add_argument("--warranty-miles", type=int, default=None)
    p_upd.add_argument("--notes", default=None)
    p_upd.set_defaults(func=cmd_update_shop)

    # draft-rfqs
    p_rfq = sub.add_parser("draft-rfqs", help="Generate draft-only quote request emails, web forms, and mailto: links")
    p_rfq.add_argument("session_id")
    p_rfq.add_argument("--customer-name", default="Vehicle Owner")
    p_rfq.add_argument("--customer-phone", default="")
    p_rfq.add_argument("--customer-email", default="")
    p_rfq.add_argument("--follow-up", action="store_true", help="Generate 48h follow-up drafts for silent shops")
    p_rfq.add_argument("--dry-run", action="store_true")
    p_rfq.set_defaults(func=cmd_draft_rfqs)

    # mark-status
    p_st = sub.add_parser("mark-status", help="Update a shop's outreach status")
    p_st.add_argument("session_id")
    p_st.add_argument("shop_id")
    p_st.add_argument("--status", choices=sorted(VALID_QUOTE_STATUSES), required=True)
    p_st.set_defaults(func=cmd_mark_status)

    # record-quote
    p_rq = sub.add_parser("record-quote", help="Log a shop quote (explicit values and/or parsed from pasted email)")
    p_rq.add_argument("session_id")
    p_rq.add_argument("shop_id")
    p_rq.add_argument("--status", choices=["replied", "public_price"], default="replied")
    p_rq.add_argument("--total", type=float, default=None)
    p_rq.add_argument("--parts", type=float, default=None)
    p_rq.add_argument("--labor", type=float, default=None)
    p_rq.add_argument("--env-fees", type=float, default=None)
    p_rq.add_argument("--supplies", type=float, default=None)
    p_rq.add_argument("--diagnostic-fee", type=float, default=None)
    p_rq.add_argument("--diagnostic-waived", type=_parse_bool, default=None)
    p_rq.add_argument("--tax", type=float, default=None)
    p_rq.add_argument("--itemized", type=_parse_bool, default=None)
    p_rq.add_argument("--response-hours", type=float, default=None)
    p_rq.add_argument("--parts-tier", choices=["oem", "aftermarket", "unspecified"], default=None)
    p_rq.add_argument("--availability", default="")
    p_rq.add_argument("--warranty-months", type=int, default=None)
    p_rq.add_argument("--warranty-miles", type=int, default=None)
    p_rq.add_argument("--reply-text", default="")
    p_rq.add_argument("--reply-file", default=None)
    p_rq.set_defaults(func=cmd_record_quote)

    # score
    p_sc = sub.add_parser("score", help="Score and rank all shops in a session")
    p_sc.add_argument("session_id")
    p_sc.add_argument("--profile", choices=list(PROFILE_WEIGHTS.keys()), default=None)
    p_sc.add_argument("--responsiveness", choices=list(RESPONSIVENESS_WEIGHT_BY_IMPORTANCE.keys()), default=None)
    p_sc.add_argument("--max-distance", type=float, default=None)
    p_sc.add_argument("--weight-price", type=float, default=None)
    p_sc.add_argument("--weight-reviews", type=float, default=None)
    p_sc.add_argument("--weight-bbb", type=float, default=None)
    p_sc.add_argument("--weight-distance", type=float, default=None)
    p_sc.add_argument("--weight-responsiveness", type=float, default=None)
    p_sc.set_defaults(func=cmd_score)

    # report
    p_rep = sub.add_parser("report", help="Generate Markdown and interactive HTML comparison reports")
    p_rep.add_argument("session_id")
    p_rep.add_argument("--out-dir", default="./reports")
    p_rep.add_argument("--customer-name", default="Vehicle Owner")
    p_rep.add_argument("--print-markdown", action="store_true")
    p_rep.add_argument("--open", action="store_true", help="Open report.html in default browser")
    p_rep.set_defaults(func=cmd_report)

    return parser


def main(argv: list[str] | None = None) -> int:
    _load_dotenv_files()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, KeyError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
