"""Draft-only RFQ email, short web-form, mailto: generator, and pasted-reply parser."""

from __future__ import annotations

import json
import re
import urllib.parse
from pathlib import Path
from typing import Any

try:
    from .models import ASSETS_DIR, Session, Shop
except ImportError:
    from models import ASSETS_DIR, Session, Shop


def load_rfq_templates(path: Path | None = None) -> dict[str, Any]:
    target = path or (ASSETS_DIR / "rfq_templates.json")
    return json.loads(target.read_text(encoding="utf-8"))


def generate_rfq_for_shop(
    session: Session,
    shop: Shop,
    *,
    customer_name: str = "Vehicle Owner",
    customer_phone: str = "",
    customer_email: str = "",
    follow_up: bool = False,
) -> dict[str, Any]:
    """Generate a tailored, draft-only RFQ email, short web-form text, and mailto: link."""
    templates = load_rfq_templates()
    if follow_up:
        tmpl = templates["follow_up"]
    else:
        mode_key = "diagnostic" if session.service.mode == "diagnostic" else "routine"
        tmpl = templates[mode_key]

    v = session.vehicle
    s = session.service
    mileage_text = f"{v.mileage:,} miles" if v.mileage is not None else "Not specified"
    vin_line = f"- VIN: {v.vin}\n" if v.vin else ""
    vin_inline = f" VIN: {v.vin}." if v.vin else ""
    parts_pref = (
        "OEM or OEM-equivalent parts preferred"
        if s.oem_parts_preferred
        else "Quality OEM-equivalent or reputable aftermarket parts"
    )
    scope_notes_line = f"- Additional notes: {s.scope_notes}\n" if s.scope_notes else ""
    scope_notes_inline = f" Notes: {s.scope_notes}." if s.scope_notes else ""
    symptoms_text = "; ".join(s.symptoms) if s.symptoms else "See description above"
    obd_line = f"- OBD-II code(s): {', '.join(s.obd_codes)}\n" if s.obd_codes else ""
    obd_inline = f" Codes: {', '.join(s.obd_codes)}." if s.obd_codes else ""
    likely_causes_line = (
        f"- Suspected area(s): {', '.join(s.likely_causes)}\n" if s.likely_causes else ""
    )

    extra_questions = []
    if session.baseline and session.baseline.rfq_specific_questions:
        extra_questions = session.baseline.rfq_specific_questions[:2]
    if extra_questions:
        bullets = "\n".join(f"- {q}" for q in extra_questions)
        extra_questions_block = f"\nA quick couple of service-specific questions:\n{bullets}\n"
    else:
        extra_questions_block = ""

    contact_bits = []
    if customer_phone:
        contact_bits.append(f"Phone: {customer_phone}")
    if customer_email:
        contact_bits.append(f"Email: {customer_email}")
    customer_contact_block = ("\n" + " | ".join(contact_bits)) if contact_bits else ""

    ctx = {
        "shop_name": shop.name,
        "service_title": s.title,
        "vehicle_summary": v.summary(),
        "vehicle_full": v.full_description(),
        "mileage_text": mileage_text,
        "vin_line": vin_line,
        "vin_inline": vin_inline,
        "parts_preference": parts_pref,
        "scope_notes_line": scope_notes_line,
        "scope_notes_inline": scope_notes_inline,
        "symptoms_text": symptoms_text,
        "obd_line": obd_line,
        "obd_inline": obd_inline,
        "likely_causes_line": likely_causes_line,
        "extra_questions_block": extra_questions_block,
        "customer_name": customer_name,
        "customer_contact_block": customer_contact_block,
    }

    subject = tmpl["subject"].format(**ctx)
    email_body = tmpl["email_body"].format(**ctx)
    web_form_body = tmpl["web_form_body"].format(**ctx)
    if len(web_form_body) > 600:
        web_form_body = web_form_body[:597].rstrip() + "..."

    mailto_url = ""
    if shop.email:
        params = urllib.parse.urlencode({"subject": subject, "body": email_body}, quote_via=urllib.parse.quote)
        mailto_url = f"mailto:{shop.email}?{params}"

    return {
        "shop_id": shop.shop_id,
        "shop_name": shop.name,
        "to_email": shop.email,
        "contact_form_url": shop.contact_form_url,
        "phone": shop.phone,
        "quote_status": shop.quote.status,
        "follow_up": follow_up,
        "subject": subject,
        "email_body": email_body,
        "web_form_body": web_form_body,
        "mailto_url": mailto_url,
    }


def generate_rfqs_for_session(
    session: Session,
    *,
    customer_name: str = "Vehicle Owner",
    customer_phone: str = "",
    customer_email: str = "",
    follow_up: bool = False,
    mark_drafted: bool = True,
) -> list[dict[str, Any]]:
    """Generate draft RFQs for applicable shops in a session."""
    drafts: list[dict[str, Any]] = []
    for shop in session.shops:
        if follow_up and shop.quote.status not in ("sent", "no_response"):
            continue
        if not follow_up and shop.quote.status in ("replied", "public_price", "declined"):
            continue
        draft = generate_rfq_for_shop(
            session,
            shop,
            customer_name=customer_name,
            customer_phone=customer_phone,
            customer_email=customer_email,
            follow_up=follow_up,
        )
        if mark_drafted and not follow_up and shop.quote.status == "not_started":
            shop.quote.status = "drafted"
            draft["quote_status"] = "drafted"
        drafts.append(draft)
    return drafts


_MONEY_PAT = r"\$\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)"


def _parse_money(raw: str) -> float:
    return float("".join(raw.split(",")))


def parse_reply_text(reply_text: str) -> dict[str, Any]:
    """Best-effort parser extracting candidate prices, diagnostic policy, and warranty from pasted shop email."""
    text = reply_text or ""
    extracted: dict[str, Any] = {
        "total_usd": None,
        "parts_usd": None,
        "labor_usd": None,
        "environmental_fees_usd": None,
        "shop_supplies_usd": None,
        "diagnostic_fee_usd": None,
        "diagnostic_fee_waived": None,
        "tax_usd": None,
        "warranty_months": None,
        "warranty_miles": None,
        "parts_tier": "",
        "is_itemized": False,
    }

    field_patterns = {
        "total_usd": re.compile(r"(?:total|out[\s-]the[\s-]door|estimate|grand total)[^$\n]{0,30}" + _MONEY_PAT, re.IGNORECASE),
        "parts_usd": re.compile(r"(?:parts?)[^$\n]{0,25}" + _MONEY_PAT, re.IGNORECASE),
        "labor_usd": re.compile(r"(?:labor)[^$\n]{0,25}" + _MONEY_PAT, re.IGNORECASE),
        "environmental_fees_usd": re.compile(r"(?:env(?:ironmental)?|disposal|hazmat|waste)[^$\n]{0,25}" + _MONEY_PAT, re.IGNORECASE),
        "shop_supplies_usd": re.compile(r"(?:shop\s+supplies|supplies)[^$\n]{0,25}" + _MONEY_PAT, re.IGNORECASE),
        "diagnostic_fee_usd": re.compile(r"(?:diag(?:nostic)?(?:\s+fee)?)[^$\n]{0,25}" + _MONEY_PAT, re.IGNORECASE),
        "tax_usd": re.compile(r"(?:sales\s+tax|tax)[^$\n]{0,20}" + _MONEY_PAT, re.IGNORECASE),
    }

    for key, pat in field_patterns.items():
        match = pat.search(text)
        if match:
            extracted[key] = _parse_money(match.group(1))

    # Fallback: if no labeled total, look at largest dollar amount or sum of parts+labor
    if extracted["total_usd"] is None:
        if extracted["parts_usd"] is not None and extracted["labor_usd"] is not None:
            extracted["total_usd"] = round(
                (extracted["parts_usd"] or 0.0)
                + (extracted["labor_usd"] or 0.0)
                + (extracted["environmental_fees_usd"] or 0.0)
                + (extracted["shop_supplies_usd"] or 0.0)
                + (extracted["tax_usd"] or 0.0),
                2,
            )
        else:
            all_amounts = [_parse_money(m) for m in re.findall(_MONEY_PAT, text)]
            if all_amounts:
                extracted["total_usd"] = max(all_amounts)

    if extracted["parts_usd"] is not None and extracted["labor_usd"] is not None:
        extracted["is_itemized"] = True

    if re.search(r"waiv(?:ed|e)|credit(?:ed)?\s+toward|applied\s+toward|goes\s+toward", text, re.IGNORECASE):
        extracted["diagnostic_fee_waived"] = True
    elif re.search(r"not\s+waiv|separate\s+diagnostic|non-refundable\s+diagnostic", text, re.IGNORECASE):
        extracted["diagnostic_fee_waived"] = False

    if re.search(r"\boem\b|factory\s+parts|genuine\s+parts", text, re.IGNORECASE):
        extracted["parts_tier"] = "oem"
    elif re.search(r"aftermarket|napa|duralast|moog|akebono|centric", text, re.IGNORECASE):
        extracted["parts_tier"] = "aftermarket"

    w_match = re.search(
        r"(\d{1,2})\s*[- ]?(month|mo|year|yr)s?\.?\s*(?:/|or)\s*(\d{2,3})(?:[,.]?000|k)\s*[- ]?mile",
        text,
        re.IGNORECASE,
    )
    if w_match:
        num = int(w_match.group(1))
        unit = w_match.group(2).lower()
        miles = int(w_match.group(3)) * 1000
        extracted["warranty_months"] = num * 12 if unit.startswith("y") else num
        extracted["warranty_miles"] = miles

    return extracted
