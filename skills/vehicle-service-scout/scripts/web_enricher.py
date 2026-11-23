"""Polite shop website enrichment (emails, quote forms, certs, warranty, specials) & BBB search planner."""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import Any

try:
    from .models import Shop
except ImportError:
    from models import Shop

USER_AGENT = "VehicleServiceScout/1.0 (local-skill; polite-metadata-reader)"

EMAIL_REGEX = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,12}\b")
IGNORED_EMAIL_DOMAINS = (
    "example.com",
    "example.org",
    "sentry.io",
    "wixpress.com",
    "squarespace.com",
    "wordpress.com",
    "godaddy.com",
    "domain.com",
    "email.com",
    "yoursite.com",
    "googleapis.com",
    "w3.org",
)
IGNORED_EMAIL_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")

ANTI_BOT_MARKERS = (
    "cf-browser-verification",
    "challenge-platform",
    "just a moment...",
    "verify you are human",
    "g-recaptcha",
    "hcaptcha",
    "turnstile",
    "access denied",
)

CERTIFICATION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ASE Blue Seal", re.compile(r"\base\s+blue\s+seal\b", re.IGNORECASE)),
    ("ASE Certified", re.compile(r"\base[\s-]+certified\b|\base\s+master\b", re.IGNORECASE)),
    ("AAA Approved", re.compile(r"\baaa\s+approved\b|\baaa\s+auto\s+repair\b", re.IGNORECASE)),
    ("RepairPal Certified", re.compile(r"\brepairpal\s+certified\b|\brepairpal\b", re.IGNORECASE)),
    ("NAPA AutoCare", re.compile(r"\bnapa\s+autocare\b", re.IGNORECASE)),
    ("TechNet Professional", re.compile(r"\btechnet\s+professional\b|\btechnet\b", re.IGNORECASE)),
    ("Carfax Top-Rated", re.compile(r"\bcarfax\s+top[\s-]rated\b|\bcarfax\s+service\b", re.IGNORECASE)),
    ("BBB Accredited Badge", re.compile(r"\bbbb\s+accredited\b", re.IGNORECASE)),
]

WARRANTY_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"(\d{1,2})\s*[- ]?(?:month|mo)\.?\s*(?:/|or)\s*(\d{2,3})[,.]?000\s*[- ]?mile",
        re.IGNORECASE,
    ),
    re.compile(
        r"(\d)\s*[- ]?(?:year|yr)s?\.?\s*(?:/|or)\s*(\d{2,3})[,.]?000\s*[- ]?mile",
        re.IGNORECASE,
    ),
    re.compile(
        r"(\d{1,2})\s*[- ]?(?:month|mo)\.?\s*(?:/|or)\s*(\d{2,3})k\s*[- ]?mile",
        re.IGNORECASE,
    ),
    re.compile(
        r"(\d)\s*[- ]?(?:year|yr)s?\.?\s*(?:/|or)\s*(\d{2,3})k\s*[- ]?mile",
        re.IGNORECASE,
    ),
]

SPECIAL_LINE_REGEX = re.compile(
    r"([^.\n]{0,70}(?:\$\s*\d{2,4}(?:\.\d{2})?|free\s+(?:diagnostic|inspection|brake\s+check|estimate)|oil\s+change\s+special|coupon)[^.\n]{0,80})",
    re.IGNORECASE,
)

INTERNAL_LINK_KEYWORDS = (
    "contact",
    "quote",
    "estimate",
    "appointment",
    "schedule",
    "special",
    "coupon",
    "pricing",
    "service",
    "about",
    "warranty",
)


class _SimpleHTMLInspector(HTMLParser):
    """Lightweight stdlib HTML parser collecting visible text, mailto links, and internal links."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.text_chunks: list[str] = []
        self.mailto_emails: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._current_href: str | None = None
        self._current_link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l in ("script", "style", "noscript"):
            self._skip_depth += 1
            return
        if tag_l == "a":
            href = ""
            for k, v in attrs:
                if k.lower() == "href" and v:
                    href = v.strip()
                    break
            if href.lower().startswith("mailto:"):
                raw = href[7:].split("?", 1)[0].strip()
                if raw:
                    self.mailto_emails.append(raw)
            elif href:
                self._current_href = href
                self._current_link_text = []

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if tag_l == "a" and self._current_href is not None:
            label = " ".join("".join(self._current_link_text).split())
            self.links.append((self._current_href, label))
            self._current_href = None
            self._current_link_text = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        cleaned = data.strip()
        if cleaned:
            self.text_chunks.append(cleaned)
            if self._current_href is not None:
                self._current_link_text.append(cleaned)


def _is_valid_contact_email(email: str) -> bool:
    lower = email.strip().lower()
    if any(lower.endswith(ext) for ext in IGNORED_EMAIL_EXTENSIONS):
        return False
    if "@" not in lower:
        return False
    domain = lower.split("@", 1)[1]
    if any(bad in domain for bad in IGNORED_EMAIL_DOMAINS):
        return False
    return True


def _is_anti_bot_page(html: str) -> bool:
    sample = (html or "")[:4000].lower()
    return any(marker in sample for marker in ANTI_BOT_MARKERS)


def extract_signals_from_html(html: str, base_url: str) -> dict[str, Any]:
    """Extract emails, contact/quote form URLs, certifications, warranties, and specials from HTML."""
    parser = _SimpleHTMLInspector()
    try:
        parser.feed(html or "")
    except Exception:
        pass

    visible_text = "\n".join(parser.text_chunks)

    # Emails (mailto first, then visible text)
    emails: list[str] = []
    for candidate in parser.mailto_emails + EMAIL_REGEX.findall(visible_text):
        cleaned = candidate.strip().rstrip(".,;:")
        if _is_valid_contact_email(cleaned) and cleaned.lower() not in [e.lower() for e in emails]:
            emails.append(cleaned)

    # Contact/quote form URLs and follow-up internal pages
    base_host = urllib.parse.urlparse(base_url).netloc.lower()
    contact_form_url = ""
    candidate_subpages: list[str] = []
    for href, label in parser.links:
        if href.startswith(("#", "javascript:", "tel:")):
            continue
        full_url = urllib.parse.urljoin(base_url, href)
        parsed = urllib.parse.urlparse(full_url)
        if parsed.scheme not in ("http", "https"):
            continue
        if base_host and parsed.netloc.lower() != base_host:
            continue
        combo = f"{parsed.path} {label}".lower()
        if not contact_form_url and any(
            kw in combo for kw in ("quote", "estimate", "contact", "appointment", "schedule")
        ):
            contact_form_url = full_url
        if any(kw in combo for kw in INTERNAL_LINK_KEYWORDS):
            norm = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
            if norm != base_url.rstrip("/") and norm not in candidate_subpages:
                candidate_subpages.append(norm)

    # Certifications
    certs: list[str] = []
    for label, pattern in CERTIFICATION_PATTERNS:
        if pattern.search(visible_text):
            certs.append(label)

    # Warranty extraction
    warranty_months: int | None = None
    warranty_miles: int | None = None
    for idx, pat in enumerate(WARRANTY_PATTERNS):
        match = pat.search(visible_text)
        if match:
            first_num = int(match.group(1))
            miles_k = int(match.group(2))
            # Patterns 1 and 3 are year-based
            months = first_num * 12 if idx in (1, 3) else first_num
            miles = miles_k * 1000
            if 3 <= months <= 120 and 3000 <= miles <= 200000:
                warranty_months = months
                warranty_miles = miles
                break

    # Published specials / pricing snippets
    specials: list[str] = []
    for match in SPECIAL_LINE_REGEX.finditer(visible_text):
        snippet = " ".join(match.group(1).split())
        if 10 <= len(snippet) <= 140 and snippet not in specials:
            specials.append(snippet)
        if len(specials) >= 4:
            break

    return {
        "emails": emails,
        "contact_form_url": contact_form_url,
        "certifications": certs,
        "warranty_months": warranty_months,
        "warranty_miles": warranty_miles,
        "published_specials": specials,
        "candidate_subpages": candidate_subpages[:3],
    }


def _fetch_html(url: str, timeout: float = 8.0) -> tuple[str | None, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" not in ctype and "application/xhtml" not in ctype and ctype:
                return None, f"skipped_non_html:{ctype}"
            raw = resp.read(350_000).decode("utf-8", errors="replace")
            if _is_anti_bot_page(raw):
                return None, "gated_use_web_search"
            return raw, "ok"
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 429):
            return None, f"gated_http_{exc.code}"
        return None, f"http_{exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return None, f"fetch_error:{exc}"


def _extract_city_hint(address: str, fallback_location: str) -> str:
    parts = [p.strip() for p in (address or "").split(",") if p.strip()]
    if len(parts) >= 3:
        return f"{parts[-3]} {parts[-2].split()[0]}"
    if len(parts) == 2:
        return parts[1]
    return fallback_location


def build_reputation_queries(shop: Shop, fallback_location: str = "") -> dict[str, str]:
    """Build exact, ready-to-run agent web-search queries for BBB and cross-site reviews."""
    city = _extract_city_hint(shop.address, fallback_location)
    return {
        "bbb_query": f'site:bbb.org "{shop.name}" "{city}"',
        "bbb_fallback_query": f'"{shop.name}" "{city}" "Better Business Bureau" rating complaints',
        "secondary_reviews_query": f'"{shop.name}" "{city}" (RepairPal OR Carfax OR Yelp) reviews',
    }


def enrich_shop_from_website(
    shop: Shop,
    *,
    fallback_location: str = "",
    max_subpages: int = 2,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """
    Politely inspect a shop's own public website (never bypassing anti-bot pages)
    to extract contact email, quote form URL, certifications, warranty, and specials.
    """
    queries = build_reputation_queries(shop, fallback_location=fallback_location)
    if not shop.website:
        return {
            "shop_id": shop.shop_id,
            "name": shop.name,
            "website_status": "no_website",
            "extracted": {},
            "research_queries": queries,
        }

    base_url = shop.website.strip()
    if not base_url.startswith(("http://", "https://")):
        base_url = "https://" + base_url

    html, status = _fetch_html(base_url, timeout=timeout)
    if not html:
        return {
            "shop_id": shop.shop_id,
            "name": shop.name,
            "website_status": status,
            "extracted": {},
            "research_queries": queries,
        }

    combined = extract_signals_from_html(html, base_url)
    visited = [base_url]

    # Follow up to max_subpages relevant internal pages (e.g. /contact, /specials)
    for sub_url in combined.get("candidate_subpages", [])[:max_subpages]:
        sub_html, sub_status = _fetch_html(sub_url, timeout=timeout)
        if not sub_html:
            continue
        visited.append(sub_url)
        sub_sig = extract_signals_from_html(sub_html, sub_url)
        for email in sub_sig["emails"]:
            if email.lower() not in [e.lower() for e in combined["emails"]]:
                combined["emails"].append(email)
        if not combined["contact_form_url"] and sub_sig["contact_form_url"]:
            combined["contact_form_url"] = sub_sig["contact_form_url"]
        for cert in sub_sig["certifications"]:
            if cert not in combined["certifications"]:
                combined["certifications"].append(cert)
        if combined["warranty_months"] is None and sub_sig["warranty_months"] is not None:
            combined["warranty_months"] = sub_sig["warranty_months"]
            combined["warranty_miles"] = sub_sig["warranty_miles"]
        for sp in sub_sig["published_specials"]:
            if sp not in combined["published_specials"] and len(combined["published_specials"]) < 5:
                combined["published_specials"].append(sp)

    # Apply newly discovered fields onto the Shop object without clobbering manual entries
    if not shop.email and combined["emails"]:
        shop.email = combined["emails"][0]
    if not shop.contact_form_url and combined["contact_form_url"]:
        shop.contact_form_url = combined["contact_form_url"]
    for cert in combined["certifications"]:
        if cert not in shop.certifications:
            shop.certifications.append(cert)
    if shop.warranty_months is None and combined["warranty_months"] is not None:
        shop.warranty_months = combined["warranty_months"]
        shop.warranty_miles = combined["warranty_miles"]
    for sp in combined["published_specials"]:
        if sp not in shop.published_specials:
            shop.published_specials.append(sp)

    return {
        "shop_id": shop.shop_id,
        "name": shop.name,
        "website_status": "ok",
        "pages_scanned": visited,
        "extracted": {
            "emails": combined["emails"],
            "contact_form_url": combined["contact_form_url"],
            "certifications": combined["certifications"],
            "warranty_months": combined["warranty_months"],
            "warranty_miles": combined["warranty_miles"],
            "published_specials": combined["published_specials"],
        },
        "research_queries": queries,
    }
