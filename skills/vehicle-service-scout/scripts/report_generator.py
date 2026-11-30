"""Markdown and self-contained interactive HTML comparison report generator."""

from __future__ import annotations

import html
import json
from typing import Any

try:
    from .disclaimer import DISCLAIMER_POINTS, DISCLAIMER_SHORT
    from .models import Session
    from .rfq_generator import generate_rfq_for_shop
    from .scorer import PROFILE_WEIGHTS, score_session
except ImportError:
    from disclaimer import DISCLAIMER_POINTS, DISCLAIMER_SHORT
    from models import Session
    from rfq_generator import generate_rfq_for_shop
    from scorer import PROFILE_WEIGHTS, score_session


def _fmt_money(val: float | None) -> str:
    if val is None:
        return "—"
    return f"${val:,.2f}"


def _safe_json_for_script(obj: Any) -> str:
    return (
        json.dumps(obj, ensure_ascii=False)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def generate_markdown(
    session: Session,
    scored: dict[str, Any] | None = None,
    *,
    customer_name: str = "Vehicle Owner",
) -> str:
    """Generate a chat- and terminal-friendly GitHub-Flavored Markdown comparison report."""
    result = scored or score_session(session)
    v = session.vehicle
    s = session.service
    b = session.baseline
    shops_by_id = {sh.shop_id: sh for sh in session.shops}
    w = result["weights"]

    lines: list[str] = []
    lines.append(f"# Vehicle Service Scout Report — {s.title}")
    lines.append("")
    lines.append(
        f"- **Session ID:** `{session.session_id}`  \n"
        f"- **Vehicle:** {v.full_description()}"
        + (f" ({v.mileage:,} mi)" if v.mileage is not None else "")
        + (f" | VIN: `{v.vin}`" if v.vin else "")
        + f"  \n- **Location:** {session.location.query} (Max target radius: {result['max_distance_miles']:.0f} mi)  \n"
        f"- **Mode:** `{s.mode}` | **Scoring Profile:** `{result['profile']}` | **Responsiveness Importance:** `{result['responsiveness_importance']}`"
    )
    lines.append("")

    # Safety red-flag alert
    if s.safety_flags:
        lines.append("> [!CAUTION]")
        lines.append("> **Safety Red Flag(s) Noted:** " + "; ".join(s.safety_flags))
        lines.append("> Consider towing rather than driving the vehicle while comparing quotes.")
        lines.append("")

    # NHTSA open recalls alert
    if v.open_recalls:
        lines.append(f"> [!WARNING]")
        lines.append(f"> **NHTSA Open Safety Recalls ({len(v.open_recalls)} found for {v.summary()}):** Check if your issue is covered — dealership recall repairs are **FREE ($0)**.")
        for rec in v.open_recalls[:5]:
            lines.append(f"> - **{rec.campaign_number}** ({rec.component}): {rec.summary[:160]}")
        lines.append("")

    # Diagnostic summary
    if s.mode == "diagnostic":
        lines.append("## Diagnostic Triage Summary")
        if s.symptoms:
            lines.append("- **Symptoms:** " + "; ".join(s.symptoms))
        if s.obd_codes:
            lines.append("- **OBD-II Codes:** " + ", ".join(f"`{c}`" for c in s.obd_codes))
        if s.likely_causes:
            lines.append("- **Likely Causes to Verify:** " + "; ".join(s.likely_causes))
        if s.scope_notes:
            lines.append(f"- **Scope Notes:** {s.scope_notes}")
        lines.append("")

    # Baseline cost estimate
    if b:
        lines.append("## Fair-Price Baseline Estimate")
        lines.append(
            f"Estimated local fair range ({b.shop_type}, `{b.cost_tier}` market @ **${b.labor_rate_usd:.0f}/hr**): "
            f"**{_fmt_money(b.total_low_usd)} – {_fmt_money(b.total_high_usd)}** "
            f"(Expected: **{_fmt_money(b.total_expected_usd)}**)"
        )
        lines.append("")
        lines.append("| Component | Low | Expected | High |")
        lines.append("| :--- | :---: | :---: | :---: |")
        lines.append(
            f"| Parts (incl. {b.parts_markup_factor:.2f}x shop markup) | {_fmt_money(b.parts_shop_low_usd)} | {_fmt_money(b.parts_shop_expected_usd)} | {_fmt_money(b.parts_shop_high_usd)} |"
        )
        lines.append(
            f"| Labor ({b.labor_hours_low:.1f}–{b.labor_hours_high:.1f} hrs @ ${b.labor_rate_usd:.0f}/hr) | {_fmt_money(b.labor_low_usd)} | {_fmt_money(b.labor_expected_usd)} | {_fmt_money(b.labor_high_usd)} |"
        )
        lines.append(
            f"| Shop Supplies | {_fmt_money(b.shop_supplies_usd)} | {_fmt_money(b.shop_supplies_usd)} | {_fmt_money(b.shop_supplies_usd)} |"
        )
        env_labels = ", ".join(item["label"] for item in b.environmental_fees_detail) or "None"
        lines.append(
            f"| Environmental / Disposal Fees ({env_labels}) | {_fmt_money(b.environmental_fees_usd)} | {_fmt_money(b.environmental_fees_usd)} | {_fmt_money(b.environmental_fees_usd)} |"
        )
        if b.diagnostic_fee_usd > 0:
            lines.append(
                f"| Diagnostic Fee (often waived/credited with repair) | $0.00 | $0.00 (if waived) | {_fmt_money(b.diagnostic_fee_usd)} |"
            )
        lines.append(
            f"| Sales Tax ({b.sales_tax_rate * 100:.1f}%) | {_fmt_money(b.tax_low_usd)} | {_fmt_money(b.tax_expected_usd)} | {_fmt_money(b.tax_high_usd)} |"
        )
        lines.append(
            f"| **Estimated Total** | **{_fmt_money(b.total_low_usd)}** | **{_fmt_money(b.total_expected_usd)}** | **{_fmt_money(b.total_high_usd)}** |"
        )
        lines.append("")
        if b.common_upsells_to_watch:
            lines.append("**Common Upsells to Watch Out For:** " + " • ".join(b.common_upsells_to_watch))
            lines.append("")

    # Shop comparison table
    lines.append(f"## Auto Shop Comparison ({len(result['rankings'])} Shops)")
    lines.append(
        f"Active weights — Price: **{w['price']*100:.0f}%** | Reviews: **{w['reviews']*100:.0f}%** | "
        f"BBB: **{w['bbb']*100:.0f}%** | Distance: **{w['distance']*100:.0f}%** | "
        f"Responsiveness: **{w['responsiveness']*100:.0f}%**"
    )
    lines.append("")

    if not result["rankings"]:
        lines.append("_No shops added to this session yet._")
    else:
        lines.append(
            "| Rank | Shop | Quote | vs. Baseline | Reviews | BBB | Distance | Status | Score |"
        )
        lines.append("| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for entry in result["rankings"]:
            sh = shops_by_id[entry["shop_id"]]
            verdict = entry["baseline_verdict"]
            delta_str = (
                f"{verdict['label']} ({verdict['delta_pct']:+.0f}%)"
                if verdict.get("delta_pct") is not None
                else verdict.get("label", "Pending")
            )
            g_str = (
                f"{sh.google_rating:.1f}★ ({sh.google_review_count})"
                if sh.google_rating is not None
                else "—"
            )
            if sh.secondary_rating is not None:
                g_str += f" / {sh.secondary_source or '2nd'} {sh.secondary_rating:.1f}★"
            bbb_str = f"{sh.bbb_grade}" + (" ✓" if sh.bbb_accredited else "")
            dist_str = f"{sh.distance_miles:.1f} mi" if sh.distance_miles is not None else "—"
            lines.append(
                f"| #{entry['rank']} | **{sh.name}** (`{sh.shop_type}`) | {_fmt_money(entry['quote_total_usd'])} | "
                f"{delta_str} | {g_str} | {bbb_str} | {dist_str} | `{entry['quote_status']}` | **{entry['composite_score']:.1f}** |"
            )
        lines.append("")

        # Winner callouts
        winners = result["winners"]
        callout_bits = []
        if winners.get("best_overall"):
            callout_bits.append(f"- **Best Overall:** {shops_by_id[winners['best_overall']].name}")
        if winners.get("best_price"):
            bp = shops_by_id[winners["best_price"]]
            callout_bits.append(f"- **Best Price:** {bp.name} ({_fmt_money(bp.quote.total_usd)})")
        if winners.get("highest_quality"):
            callout_bits.append(f"- **Highest Quality (Reviews + BBB):** {shops_by_id[winners['highest_quality']].name}")
        if winners.get("closest"):
            cl = shops_by_id[winners["closest"]]
            callout_bits.append(f"- **Closest:** {cl.name} ({cl.distance_miles:.1f} mi)")
        if callout_bits:
            lines.append("### Top Picks")
            lines.extend(callout_bits)
            lines.append("")

        # Per-shop notes & warnings
        lines.append("### Shop Highlights, Certifications & Warnings")
        for entry in result["rankings"]:
            sh = shops_by_id[entry["shop_id"]]
            extras = []
            if sh.certifications:
                extras.append("Certs: " + ", ".join(sh.certifications))
            if sh.warranty_months:
                w_mi = f" / {sh.warranty_miles:,} mi" if sh.warranty_miles else ""
                extras.append(f"Warranty: {sh.warranty_months} mo{w_mi}")
            if sh.quote.earliest_availability:
                extras.append(f"Next slot: {sh.quote.earliest_availability}")
            if sh.phone:
                extras.append(f"Phone: {sh.phone}")
            if sh.email:
                extras.append(f"Email: {sh.email}")
            elif sh.contact_form_url:
                extras.append(f"Form: {sh.contact_form_url}")

            lines.append(f"- **#{entry['rank']} {sh.name}** — " + (" | ".join(extras) if extras else "No extra metadata"))
            for warn in entry["warnings"]:
                lines.append(f"  - ⚠️ {warn}")
            if sh.notes:
                lines.append(f"  - Note: {sh.notes}")
        lines.append("")

    # Pending outreach reminders
    pending = [sh for sh in session.shops if sh.quote.status in ("not_started", "drafted", "sent")]
    if pending:
        lines.append("### Pending Outreach")
        for sh in pending:
            contact = sh.email or sh.contact_form_url or sh.phone or "Look up contact"
            lines.append(f"- **{sh.name}** (`{sh.quote.status}`) — {contact}")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(f"> ⚠️ **{DISCLAIMER_SHORT}**")
    lines.append(">")
    for point in DISCLAIMER_POINTS:
        lines.append(f"> - {point}")
    lines.append("")

    return "\n".join(lines).strip() + "\n"


def generate_html(
    session: Session,
    scored: dict[str, Any] | None = None,
    *,
    customer_name: str = "Vehicle Owner",
) -> str:
    """Generate a self-contained single-file interactive HTML comparison dashboard."""
    result = scored or score_session(session)
    v = session.vehicle
    s = session.service
    b = session.baseline
    shops_by_id = {sh.shop_id: sh for sh in session.shops}

    # Build client-side dataset for live weight sliders & RFQ copy buttons
    client_shops = []
    for entry in result["rankings"]:
        sh = shops_by_id[entry["shop_id"]]
        rfq = generate_rfq_for_shop(session, sh, customer_name=customer_name)
        client_shops.append(
            {
                "shop_id": sh.shop_id,
                "name": sh.name,
                "shop_type": sh.shop_type,
                "address": sh.address,
                "phone": sh.phone,
                "email": sh.email,
                "contact_form_url": sh.contact_form_url,
                "website": sh.website,
                "distance_miles": sh.distance_miles,
                "google_rating": sh.google_rating,
                "google_review_count": sh.google_review_count,
                "secondary_source": sh.secondary_source,
                "secondary_rating": sh.secondary_rating,
                "secondary_review_count": sh.secondary_review_count,
                "bbb_grade": sh.bbb_grade,
                "bbb_accredited": sh.bbb_accredited,
                "bbb_complaints_3yr": sh.bbb_complaints_3yr,
                "bbb_unresolved_complaints": sh.bbb_unresolved_complaints,
                "certifications": sh.certifications,
                "warranty_months": sh.warranty_months,
                "warranty_miles": sh.warranty_miles,
                "published_specials": sh.published_specials,
                "notes": sh.notes,
                "quote_status": sh.quote.status,
                "quote_total_usd": sh.quote.total_usd,
                "parts_usd": sh.quote.parts_usd,
                "labor_usd": sh.quote.labor_usd,
                "env_fees_usd": sh.quote.environmental_fees_usd,
                "supplies_usd": sh.quote.shop_supplies_usd,
                "tax_usd": sh.quote.tax_usd,
                "availability": sh.quote.earliest_availability,
                "has_quote": entry["has_quote"],
                "baseline_verdict": entry["baseline_verdict"],
                "subscores": entry["subscores"],
                "warnings": entry["warnings"],
                "rfq": {
                    "subject": rfq["subject"],
                    "email_body": rfq["email_body"],
                    "web_form_body": rfq["web_form_body"],
                    "mailto_url": rfq["mailto_url"],
                },
            }
        )

    client_payload = {
        "weights": result["weights"],
        "profile": result["profile"],
        "responsiveness_importance": result["responsiveness_importance"],
        "profiles": PROFILE_WEIGHTS,
        "has_any_quote": result["quoted_shop_count"] > 0,
        "shops": client_shops,
    }

    # Build baseline breakdown visual bar
    baseline_html = ""
    if b and b.total_expected_usd > 0:
        parts_pct = (b.parts_shop_expected_usd / b.total_expected_usd) * 100.0
        labor_pct = (b.labor_expected_usd / b.total_expected_usd) * 100.0
        fees_val = b.shop_supplies_usd + b.environmental_fees_usd
        fees_pct = (fees_val / b.total_expected_usd) * 100.0
        tax_pct = max(0.0, 100.0 - parts_pct - labor_pct - fees_pct)
        env_items = ", ".join(f"{e['label']} (${e['usd']:.2f})" for e in b.environmental_fees_detail) or "None"
        upsells_html = "".join(
            f"<li>{html.escape(u)}</li>" for u in b.common_upsells_to_watch
        )
        baseline_html = f"""
        <section class="card">
          <div class="card-header">
            <h2>Fair-Price Baseline Estimate</h2>
            <span class="pill">{html.escape(b.shop_type.title())} • {html.escape(b.cost_tier.replace('_', ' ').title())} Market (${b.labor_rate_usd:.0f}/hr)</span>
          </div>
          <div class="baseline-grid">
            <div class="metric"><div class="metric-label">Low Estimate</div><div class="metric-value">{_fmt_money(b.total_low_usd)}</div></div>
            <div class="metric metric-primary"><div class="metric-label">Expected Fair Price</div><div class="metric-value">{_fmt_money(b.total_expected_usd)}</div></div>
            <div class="metric"><div class="metric-label">High Estimate</div><div class="metric-value">{_fmt_money(b.total_high_usd)}</div></div>
          </div>
          <div class="stacked-bar" aria-label="Baseline cost breakdown">
            <div class="seg seg-parts" style="width:{parts_pct:.1f}%" title="Parts: {_fmt_money(b.parts_shop_expected_usd)}"></div>
            <div class="seg seg-labor" style="width:{labor_pct:.1f}%" title="Labor: {_fmt_money(b.labor_expected_usd)}"></div>
            <div class="seg seg-fees" style="width:{fees_pct:.1f}%" title="Supplies + Environmental: {_fmt_money(fees_val)}"></div>
            <div class="seg seg-tax" style="width:{tax_pct:.1f}%" title="Sales Tax: {_fmt_money(b.tax_expected_usd)}"></div>
          </div>
          <div class="legend">
            <span><i class="dot seg-parts"></i>Parts ({b.parts_markup_factor:.2f}x): {_fmt_money(b.parts_shop_expected_usd)}</span>
            <span><i class="dot seg-labor"></i>Labor ({b.labor_hours_expected:.1f}h): {_fmt_money(b.labor_expected_usd)}</span>
            <span><i class="dot seg-fees"></i>Supplies ({_fmt_money(b.shop_supplies_usd)}) + Env ({_fmt_money(b.environmental_fees_usd)})</span>
            <span><i class="dot seg-tax"></i>Tax ({b.sales_tax_rate*100:.1f}%): {_fmt_money(b.tax_expected_usd)}</span>
          </div>
          <p class="muted small">Environmental fees included: {html.escape(env_items)}{f" • Diagnostic fee estimate: {_fmt_money(b.diagnostic_fee_usd)} (often waived/credited with repair)" if b.diagnostic_fee_usd > 0 else ""}</p>
          {f'<div class="upsell-box"><strong>Watch Out For Common Upsells:</strong><ul>{upsells_html}</ul></div>' if upsells_html else ''}
        </section>
        """

    safety_banner = ""
    if s.safety_flags:
        flags_text = html.escape("; ".join(s.safety_flags))
        safety_banner = f"""
        <div class="alert alert-danger">
          <strong>Safety Warning:</strong> {flags_text}. Consider towing rather than driving while collecting quotes.
        </div>
        """

    recall_banner = ""
    if v.open_recalls:
        rec_items = "".join(
            f"<li><strong>{html.escape(r.campaign_number)}</strong> ({html.escape(r.component)}): {html.escape(r.summary[:200])}</li>"
            for r in v.open_recalls[:5]
        )
        recall_banner = f"""
        <div class="alert alert-warning">
          <strong>NHTSA Open Safety Recalls ({len(v.open_recalls)} found for {html.escape(v.summary())}):</strong>
          Check whether your issue is covered — franchised dealership recall repairs are <strong>FREE ($0)</strong>.
          <ul>{rec_items}</ul>
        </div>
        """

    diag_section = ""
    if s.mode == "diagnostic":
        diag_bits = []
        if s.symptoms:
            diag_bits.append(f"<p><strong>Symptoms:</strong> {html.escape('; '.join(s.symptoms))}</p>")
        if s.obd_codes:
            diag_bits.append(f"<p><strong>OBD-II Codes:</strong> {html.escape(', '.join(s.obd_codes))}</p>")
        if s.likely_causes:
            diag_bits.append(f"<p><strong>Likely Causes to Verify:</strong> {html.escape('; '.join(s.likely_causes))}</p>")
        if s.scope_notes:
            diag_bits.append(f"<p><strong>Scope Notes:</strong> {html.escape(s.scope_notes)}</p>")
        if diag_bits:
            diag_section = f'<section class="card"><h2>Diagnostic Triage Notes</h2>{"".join(diag_bits)}</section>'

    vehicle_line = html.escape(v.full_description())
    if v.mileage is not None:
        vehicle_line += f" • {v.mileage:,} miles"
    if v.vin:
        vehicle_line += f" • VIN {html.escape(v.vin)}"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Vehicle Service Scout — {html.escape(s.title)}</title>
<style>
  :root {{
    --bg: #0f172a; --surface: #1e293b; --surface2: #273449; --border: #334155;
    --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8; --good: #22c55e;
    --warn: #f59e0b; --danger: #ef4444; --purple: #a78bfa;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 24px 18px 60px; }}
  header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 20px; }}
  h1 {{ margin: 0 0 6px; font-size: 1.7rem; }}
  h2 {{ margin: 0 0 12px; font-size: 1.15rem; }}
  .subtitle {{ color: var(--muted); font-size: 0.95rem; }}
  .card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; margin-bottom: 18px; }}
  .card-header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 12px; }}
  .pill {{ background: var(--surface2); border: 1px solid var(--border); border-radius: 999px; padding: 4px 12px; font-size: 0.82rem; color: var(--accent); }}
  .alert {{ border-radius: 12px; padding: 14px 16px; margin-bottom: 16px; border: 1px solid; }}
  .alert-danger {{ background: rgba(239,68,68,.12); border-color: rgba(239,68,68,.5); }}
  .alert-warning {{ background: rgba(245,158,11,.12); border-color: rgba(245,158,11,.5); }}
  .alert ul {{ margin: 8px 0 0; padding-left: 20px; }}
  .baseline-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-bottom: 14px; }}
  .metric {{ background: var(--surface2); border-radius: 10px; padding: 12px 14px; border: 1px solid var(--border); }}
  .metric-primary {{ border-color: var(--accent); }}
  .metric-label {{ font-size: 0.8rem; color: var(--muted); }}
  .metric-value {{ font-size: 1.45rem; font-weight: 700; margin-top: 2px; }}
  .stacked-bar {{ display: flex; height: 14px; border-radius: 999px; overflow: hidden; background: var(--surface2); margin-bottom: 10px; }}
  .seg-parts {{ background: #38bdf8; }} .seg-labor {{ background: #a78bfa; }} .seg-fees {{ background: #f59e0b; }} .seg-tax {{ background: #64748b; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 0.85rem; color: var(--muted); margin-bottom: 8px; }}
  .dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }}
  .upsell-box {{ background: rgba(245,158,11,.08); border-left: 3px solid var(--warn); padding: 10px 14px; border-radius: 8px; margin-top: 10px; font-size: 0.9rem; }}
  .upsell-box ul {{ margin: 6px 0 0; padding-left: 18px; }}
  .controls {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 12px; margin-top: 12px; }}
  .slider-box {{ background: var(--surface2); padding: 10px 12px; border-radius: 10px; border: 1px solid var(--border); }}
  .slider-box label {{ display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 6px; }}
  .slider-box input[type="range"] {{ width: 100%; accent-color: var(--accent); }}
  .btn-row {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  button, .btn-link {{ background: var(--surface2); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 6px 12px; font-size: 0.84rem; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 6px; }}
  button:hover, .btn-link:hover {{ border-color: var(--accent); color: var(--accent); }}
  button.active {{ background: rgba(56,189,248,.16); border-color: var(--accent); color: var(--accent); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  th {{ color: var(--muted); font-weight: 600; font-size: 0.8rem; text-transform: uppercase; letter-spacing: .03em; }}
  .score-badge {{ font-weight: 700; font-size: 1.05rem; color: var(--accent); }}
  .tag {{ display: inline-block; font-size: 0.75rem; padding: 2px 8px; border-radius: 999px; margin: 2px 4px 2px 0; border: 1px solid var(--border); background: var(--surface2); }}
  .tag-good {{ border-color: rgba(34,197,94,.5); color: #86efac; background: rgba(34,197,94,.12); }}
  .tag-warn {{ border-color: rgba(245,158,11,.5); color: #fcd34d; background: rgba(245,158,11,.12); }}
  .tag-danger {{ border-color: rgba(239,68,68,.5); color: #fca5a5; background: rgba(239,68,68,.12); }}
  .muted {{ color: var(--muted); }} .small {{ font-size: 0.84rem; }}
  .disclaimer {{ border-style: dashed; }} .disclaimer ul {{ margin: 6px 0 0; padding-left: 18px; }}
  .rfq-card {{ background: var(--surface2); border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin-bottom: 12px; }}
  pre.rfq-body {{ white-space: pre-wrap; background: var(--bg); padding: 12px; border-radius: 8px; border: 1px solid var(--border); font-size: 0.83rem; overflow-x: auto; }}
  .table-scroll {{ overflow-x: auto; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>🔧 {html.escape(s.title)}</h1>
      <div class="subtitle">{vehicle_line} • Near {html.escape(session.location.query)}</div>
    </div>
    <div class="pill">Session: {html.escape(session.session_id)}</div>
  </header>

  {safety_banner}
  {recall_banner}
  {diag_section}
  {baseline_html}

  <section class="card">
    <div class="card-header">
      <h2>Live Ranking Weights</h2>
      <div class="btn-row" id="presetButtons">
        <button data-profile="balanced">Balanced</button>
        <button data-profile="best_price">Best Price</button>
        <button data-profile="highest_quality">Highest Quality</button>
        <button data-profile="closest">Closest</button>
        <label class="small" style="display:flex;align-items:center;gap:6px;margin-left:8px;">
          <input type="checkbox" id="toggleResp" /> Factor in Responsiveness
        </label>
      </div>
    </div>
    <div class="controls">
      <div class="slider-box"><label><span>Price</span><strong id="lbl-price"></strong></label><input id="w-price" type="range" min="0" max="100" /></div>
      <div class="slider-box"><label><span>Online Reviews</span><strong id="lbl-reviews"></strong></label><input id="w-reviews" type="range" min="0" max="100" /></div>
      <div class="slider-box"><label><span>BBB Trust</span><strong id="lbl-bbb"></strong></label><input id="w-bbb" type="range" min="0" max="100" /></div>
      <div class="slider-box"><label><span>Distance</span><strong id="lbl-distance"></strong></label><input id="w-distance" type="range" min="0" max="100" /></div>
      <div class="slider-box"><label><span>Responsiveness</span><strong id="lbl-responsiveness"></strong></label><input id="w-responsiveness" type="range" min="0" max="100" /></div>
    </div>
  </section>

  <section class="card">
    <div class="card-header">
      <h2>Ranked Auto Shops</h2>
      <span class="muted small" id="rankingSummary"></span>
    </div>
    <div class="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Rank</th><th>Shop & Certifications</th><th>Quote</th><th>vs. Baseline</th>
            <th>Reviews</th><th>BBB</th><th>Distance</th><th>Status</th><th>Score</th>
          </tr>
        </thead>
        <tbody id="shopTableBody"></tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <div class="card-header">
      <h2>Draft-Only Quote Request (RFQ) Emails & Forms</h2>
      <span class="muted small">Copy and send manually, or open directly in your mail app</span>
    </div>
    <div id="rfqContainer"></div>
  </section>

  <footer class="card disclaimer" role="note" aria-label="Disclaimer">
    <p class="small"><strong>⚠️ {html.escape(DISCLAIMER_SHORT)}</strong></p>
    <ul class="small muted">{"".join(f"<li>{html.escape(p)}</li>" for p in DISCLAIMER_POINTS)}</ul>
  </footer>
</div>

<script>
const DATA = {_safe_json_for_script(client_payload)};
const keys = ["price", "reviews", "bbb", "distance", "responsiveness"];
let rawWeights = {{
  price: Math.round((DATA.weights.price || 0) * 100),
  reviews: Math.round((DATA.weights.reviews || 0) * 100),
  bbb: Math.round((DATA.weights.bbb || 0) * 100),
  distance: Math.round((DATA.weights.distance || 0) * 100),
  responsiveness: Math.round((DATA.weights.responsiveness || 0) * 100)
}};
let lastNonZeroResp = rawWeights.responsiveness || 10;

function esc(str) {{
  return String(str ?? "").replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[m]));
}}
function fmtMoney(v) {{
  return v == null ? "—" : "$" + Number(v).toLocaleString(undefined, {{minimumFractionDigits: 2, maximumFractionDigits: 2}});
}}
function normalizedWeights() {{
  const sum = keys.reduce((a, k) => a + Number(rawWeights[k] || 0), 0) || 1;
  const out = {{}};
  keys.forEach(k => out[k] = Number(rawWeights[k] || 0) / sum);
  return out;
}}
function computeScore(shop, w) {{
  const sub = shop.subscores;
  const qSum = w.reviews + w.bbb + w.distance + w.responsiveness;
  const qScore = qSum > 0
    ? ((sub.reviews * w.reviews + sub.bbb * w.bbb + sub.distance * w.distance + sub.responsiveness * w.responsiveness) / qSum)
    : sub.reviews;
  if (shop.has_quote && sub.price != null) {{
    return sub.price * w.price + sub.reviews * w.reviews + sub.bbb * w.bbb + sub.distance * w.distance + sub.responsiveness * w.responsiveness;
  }}
  return DATA.has_any_quote ? qScore * 0.8 : qScore;
}}
function verdictBadge(v) {{
  if (!v) return '<span class="tag">Pending</span>';
  const cls = v.flag === "great_deal" || v.flag === "fair" ? "tag-good"
    : (v.flag === "suspiciously_low" || v.flag === "overpriced" ? "tag-danger" : (v.flag === "above_market" ? "tag-warn" : ""));
  const delta = v.delta_pct != null ? ` (${{v.delta_pct >= 0 ? "+" : ""}}${{v.delta_pct.toFixed(0)}}%)` : "";
  return `<span class="tag ${{cls}}">${{esc(v.label)}}${{delta}}</span>`;
}}
function render() {{
  const w = normalizedWeights();
  keys.forEach(k => {{
    document.getElementById("w-" + k).value = rawWeights[k];
    document.getElementById("lbl-" + k).textContent = Math.round(w[k] * 100) + "%";
  }});
  document.getElementById("toggleResp").checked = rawWeights.responsiveness > 0;

  const ranked = DATA.shops.map(s => ({{ ...s, liveScore: computeScore(s, w) }}));
  ranked.sort((a, b) => {{
    const qa = (DATA.has_any_quote && a.has_quote) ? 1 : 0;
    const qb = (DATA.has_any_quote && b.has_quote) ? 1 : 0;
    if (qb !== qa) return qb - qa;
    return b.liveScore - a.liveScore;
  }});

  document.getElementById("rankingSummary").textContent =
    `${{ranked.length}} shops • ${{ranked.filter(s => s.has_quote).length}} quoted`;

  const tbody = document.getElementById("shopTableBody");
  tbody.innerHTML = ranked.map((s, idx) => {{
    const certs = (s.certifications || []).map(c => `<span class="tag">${{esc(c)}}</span>`).join("");
    const warranty = s.warranty_months ? `<div class="muted small">Warranty: ${{s.warranty_months}} mo${{s.warranty_miles ? " / " + Number(s.warranty_miles).toLocaleString() + " mi" : ""}}</div>` : "";
    const warns = (s.warnings || []).map(x => `<div class="small" style="color:#fcd34d;">⚠ ${{esc(x)}}</div>`).join("");
    const revStr = s.google_rating != null ? `${{s.google_rating.toFixed(1)}}★ (${{s.google_review_count}})` : "—";
    const secStr = s.secondary_rating != null ? `<div class="muted small">${{esc(s.secondary_source || "Other")}}: ${{s.secondary_rating.toFixed(1)}}★ (${{s.secondary_review_count}})</div>` : "";
    const bbbStr = `${{esc(s.bbb_grade || "NR")}}${{s.bbb_accredited ? " ✓" : ""}}`;
    const distStr = s.distance_miles != null ? `${{s.distance_miles.toFixed(1)}} mi` : "—";
    return `<tr>
      <td><strong>#${{idx + 1}}</strong></td>
      <td>
        <strong>${{esc(s.name)}}</strong> <span class="muted small">(${{esc(s.shop_type)}})</span>
        <div class="muted small">${{esc(s.address || s.phone || "")}}</div>
        <div>${{certs}}</div>${{warranty}}${{warns}}
      </td>
      <td><strong>${{fmtMoney(s.quote_total_usd)}}</strong>${{s.availability ? `<div class="muted small">${{esc(s.availability)}}</div>` : ""}}</td>
      <td>${{verdictBadge(s.baseline_verdict)}}</td>
      <td>${{revStr}}${{secStr}}</td>
      <td>${{bbbStr}}${{s.bbb_complaints_3yr != null ? `<div class="muted small">${{s.bbb_complaints_3yr}} complaints (3yr)</div>` : ""}}</td>
      <td>${{distStr}}</td>
      <td><span class="tag">${{esc(s.quote_status)}}</span></td>
      <td><span class="score-badge">${{s.liveScore.toFixed(1)}}</span></td>
    </tr>`;
  }}).join("");

  const rfqBox = document.getElementById("rfqContainer");
  rfqBox.innerHTML = ranked.map((s) => {{
    const mailBtn = s.rfq.mailto_url ? `<a class="btn-link" href="${{esc(s.rfq.mailto_url)}}">Open in Mail App</a>` : "";
    const formBtn = s.contact_form_url ? `<a class="btn-link" href="${{esc(s.contact_form_url)}}" target="_blank" rel="noopener">Open Web Form</a>` : "";
    return `<div class="rfq-card">
      <div class="card-header">
        <div><strong>${{esc(s.name)}}</strong> <span class="muted small">${{esc(s.email || s.contact_form_url || s.phone || "No email found")}}</span></div>
        <div class="btn-row">
          <button onclick="copyText('${{esc(s.shop_id)}}', 'email')">Copy Email</button>
          <button onclick="copyText('${{esc(s.shop_id)}}', 'web')">Copy Web Form</button>
          ${{mailBtn}}${{formBtn}}
        </div>
      </div>
      <div class="small muted">Subject: ${{esc(s.rfq.subject)}}</div>
      <pre class="rfq-body">${{esc(s.rfq.email_body)}}</pre>
    </div>`;
  }}).join("");
}}
function copyText(shopId, kind) {{
  const s = DATA.shops.find(x => x.shop_id === shopId);
  if (!s) return;
  const txt = kind === "web" ? s.rfq.web_form_body : (`Subject: ${{s.rfq.subject}}\n\n${{s.rfq.email_body}}`);
  navigator.clipboard.writeText(txt).catch(() => {{}});
}}
keys.forEach(k => {{
  document.getElementById("w-" + k).addEventListener("input", e => {{
    rawWeights[k] = Number(e.target.value);
    if (k === "responsiveness" && rawWeights[k] > 0) lastNonZeroResp = rawWeights[k];
    render();
  }});
}});
document.getElementById("toggleResp").addEventListener("change", e => {{
  rawWeights.responsiveness = e.target.checked ? (lastNonZeroResp || 10) : 0;
  render();
}});
document.querySelectorAll("#presetButtons button[data-profile]").forEach(btn => {{
  btn.addEventListener("click", () => {{
    const p = DATA.profiles[btn.dataset.profile];
    if (!p) return;
    keys.forEach(k => rawWeights[k] = Math.round(p[k] * 100));
    if (!document.getElementById("toggleResp").checked) rawWeights.responsiveness = 0;
    render();
  }});
}});
render();
</script>
</body>
</html>
"""
