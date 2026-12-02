---
name: vehicle-service-scout
description: >-
  Diagnose vehicle issues (or skip straight to scoping for routine maintenance),
  check NHTSA recalls, estimate fair baseline repair costs (parts, labor,
  environmental fees), discover and score 5 local auto shops using Google Places,
  shop websites, online reviews, BBB info, distance, and configurable quote
  responsiveness, draft quote-request emails, and generate comparison reports.
version: 1.0.0
license: MIT
user-invocable: true
metadata:
  openclaw:
    emoji: "🔧"
    requires:
      bins:
        - python3
---

# Vehicle Service Scout

You are guiding a vehicle owner through finding the best-value auto repair shop across **5 local shops** for either a **routine maintenance job** or a **symptom-based repair**.

> **Disclaimer:** This skill is provided "as is" with no guarantees of any kind. Prices, estimates, shop data, recall data, and diagnostic suggestions are informational only and may be wrong or out of date. They are not professional mechanical, legal, or financial advice. Use at your own risk; the authors accept no liability for any loss, damage, or injury arising from its use. See the **Disclaimer** guardrail below for when to show this to the user.

> **Path Note:** `{baseDir}` refers to the directory containing this `SKILL.md` file (resolved automatically by OpenClaw; in Antigravity or other agents, substitute the directory path containing this `SKILL.md`). All helper scripts live under `{baseDir}/scripts/` and require only Python 3 (standard library).

## Optional Environment Variables

- `GOOGLE_PLACES_API_KEY` *(optional)*: Enables automated local shop search, ratings, review snippets, coordinates, phone numbers, and website URLs via Google Places API (New). Without it, the workflow smoothly uses your built-in web search tool. `scout.py` automatically loads `.env` files from `./.env`, `~/.vehicle-service-scout/.env`, and `~/.openclaw/.env` without overriding exported environment variables. As written, the scripts are designed to send the key only to the Google Places API endpoint (`places.googleapis.com`) over HTTPS in a request header, and not to log or save it. If the user wants to set up a key, point them to `~/.vehicle-service-scout/.env` so the key stays out of the chat transcript.
- `VEHICLE_SCOUT_DATA_DIR` *(optional)*: Overrides session storage directory (default `~/.vehicle-service-scout/sessions`).

---

## End-to-End Workflow

### Phase 1: Vehicle Intake & Routine vs. Diagnostic Gate

1. **Collect core details** (ask only what is missing):
   - **Vehicle**: Year, Make, Model (plus Trim/Engine, Mileage, and optional 17-character VIN).
   - **Location**: ZIP code or City/State (plus max comfortable driving radius, default `15` miles).
   - **Service Request or Symptoms**: What the user needs done or what problem they're experiencing.
   - **Preferences**:
     - Parts preference (OEM vs. quality aftermarket, if any).
     - Whether **shop quote responsiveness** should affect rankings (`off`, `low`, `medium` [default], or `high`).
2. **If a VIN is provided**, decode it with the free NHTSA API:
   ```bash
   python3 {baseDir}/scripts/scout.py decode-vin "<VIN>"
   ```
3. **Classify the request**:
   - **Routine Maintenance** (oil change, tire rotation/replacement, brake pads/rotors, battery, filters, spark plugs, fluid flush, alignment, 30k/60k/90k factory service): **Skip diagnostic questioning.** Confirm exact service specs (e.g., synthetic oil weight, front vs. rear brakes, pads-only vs. pads+rotors) and move directly to Phase 2.
   - **Symptom / Unknown Issue** (noises, warning lights/OBD-II codes, leaks, vibrations, overheating, electrical/starting trouble, poor performance): Read [diagnostic-triage.md](./references/diagnostic-triage.md) and run the **Safety Red-Flag Check** FIRST. If a red flag exists (brake failure, overheating, red oil light, flashing CEL, fuel leak), warn the user not to drive and advise towing before shopping quotes. Otherwise, ask 2–4 targeted questions, present ranked likely causes + low-cost DIY/parts-store pre-checks, and define a standardized **diagnostic + likely repair scope**.
4. **Initialize the session & check free NHTSA Recalls**:
   ```bash
   python3 {baseDir}/scripts/scout.py catalog
   python3 {baseDir}/scripts/scout.py init \
     --year 2019 --make Honda --model Civic --mileage 68000 \
     --location "98101" --mode routine --catalog-key brake_pads_rotors_front \
     --title "Front Brake Pads and Rotors Replacement"
   python3 {baseDir}/scripts/scout.py recalls <SESSION_ID>
   ```
   - **Always check recalls output.** If an open NHTSA safety recall matches the user's issue, tell them immediately — dealership recall repairs are **free ($0)**.

---

### Phase 2: Baseline Cost Guestimate (Parts + Labor + Environmental Fees)

1. Compute a transparent local baseline cost (`low` / `expected` / `high`) using the built-in catalog plus any vehicle-specific parts pricing or local labor rates you look up via web search:
   ```bash
   python3 {baseDir}/scripts/scout.py estimate <SESSION_ID> \
     --cost-tier medium --shop-type independent --tax-rate 0.08
   ```
   *(Pass `--parts-expected`, `--labor-hours`, `--labor-rate`, or `--diagnostic-fee` when you have vehicle-specific benchmarks from web search.)*
2. Share the itemized baseline with the user (parts + shop markup, labor hours × hourly rate, shop supplies, environmental/disposal fees, diagnostic fee if applicable, sales tax) so they have a **fair-price anchor** before requesting shop quotes.

---

### Phase 3: Discover & Research 5 Local Auto Shops

Read [shop-research-guide.md](./references/shop-research-guide.md) when gathering shop quality & BBB signals.

1. **Discover candidate shops** (target **5 shops**):
   ```bash
   python3 {baseDir}/scripts/scout.py discover <SESSION_ID> --limit 5 --save
   ```
   - If `GOOGLE_PLACES_API_KEY` is configured, this fetches operational local shops, ratings, review counts, coordinates, phone numbers, hours, and websites and saves them to the session.
   - If no key is set, the command prints tailored web-search queries. Run web search to identify 5 well-matched local shops (aim for a mix of highly rated independent shops, a make/system specialist if relevant, and 1 reputable chain/dealership benchmark) and add each via `scout.py add-shop`.
2. **Enrich shops automatically from their own websites + build BBB search plan**:
   ```bash
   python3 {baseDir}/scripts/scout.py enrich-shops <SESSION_ID> --save
   ```
   - Politely scans each shop's public website for **contact emails**, **quote-form URLs**, **ASE / AAA / NAPA / TechNet / RepairPal / Carfax certifications**, **warranty terms**, and **published coupons or menu prices**.
   - Outputs structured queries for **BBB (`site:bbb.org`)** and secondary review sources (**Carfax / RepairPal / Yelp**).
3. **Complete BBB & secondary reputation lookup via web search**:
   - Run the generated BBB queries (`site:bbb.org "<Shop Name>" "<City>"`) to collect BBB letter grade (`A+`–`F`), accreditation (`yes/no`), 3-year complaints, and unresolved complaints. Never attempt to bypass CAPTCHAs or anti-bot pages.
   - Check for any public menu pricing (especially for routine services like oil changes, batteries, tires, or alignments) and record it with `--status public_price` + total price.
   - Update each shop via:
     ```bash
     python3 {baseDir}/scripts/scout.py update-shop <SESSION_ID> <SHOP_ID> \
       --bbb-grade "A+" --bbb-accredited true --bbb-complaints 1 --bbb-unresolved 0 \
       --secondary-source Yelp --secondary-rating 4.6 --secondary-reviews 112
     ```

---

### Phase 4: Draft-Only Quote Requests (RFQs) & Reply Tracking

1. **Generate ready-to-send RFQ drafts** (email subject/body, short web-form text, and 1-click `mailto:` links):
   ```bash
   python3 {baseDir}/scripts/scout.py draft-rfqs <SESSION_ID> --customer-name "<Name>"
   ```
   - Never send emails automatically. Present the drafted emails, web-form snippets, and `mailto:` links cleanly to the user.
   - Remind the user which shops already have public menu prices vs. which need a quote request sent.
2. **Track outreach & log replies** (either now or in a follow-up conversation using the saved `<SESSION_ID>`):
   - When the user sends RFQs:
     ```bash
     python3 {baseDir}/scripts/scout.py mark-status <SESSION_ID> <SHOP_ID> --status sent
     ```
   - When a shop replies (user pastes the email/quote text or gives numbers):
     ```bash
     python3 {baseDir}/scripts/scout.py record-quote <SESSION_ID> <SHOP_ID> \
       --total 465 --parts 210 --labor 195 --env-fees 15 --supplies 18 --tax 27 \
       --itemized true --response-hours 4.5 --warranty-months 24 --warranty-miles 24000 \
       --availability "Thursday 9am"
     ```
     *(Or pass `--reply-text "<pasted email>"` to auto-extract candidate figures first.)*
   - When a shop fails to respond after the follow-up window (or declines):
     ```bash
     python3 {baseDir}/scripts/scout.py mark-status <SESSION_ID> <SHOP_ID> --status no_response
     ```
   - To generate polite 48-hour follow-up drafts for silent shops:
     ```bash
     python3 {baseDir}/scripts/scout.py draft-rfqs <SESSION_ID> --follow-up
     ```

---

### Phase 5: Score, Rank & Generate Reports

Read [scoring-methodology.md](./references/scoring-methodology.md) if the user asks how scores are computed.

1. **Run the weighted scorer** using the user's preferences:
   ```bash
   python3 {baseDir}/scripts/scout.py score <SESSION_ID> \
     --profile balanced --responsiveness medium --max-distance 15
   ```
   - Profiles: `balanced` (default), `best_price`, `highest_quality`, `closest`.
   - Responsiveness importance: `off` (0% weight, redistributed cleanly), `low` (5%), `medium` (10%), `high` (20%).
2. **Generate Markdown + Interactive HTML Comparison Reports**:
   ```bash
   python3 {baseDir}/scripts/scout.py report <SESSION_ID> --out-dir ./reports/<SESSION_ID>
   ```
   - Present the Markdown summary table, baseline sanity-check flags (e.g., `great_deal`, `fair`, `suspiciously_low`, `overpriced`), top recommendation + runner-up, and the path to the interactive `report.html` (which includes live weight sliders and an on/off toggle for responsiveness).
   - **Interactive preview**: When running in an agent environment with a browser preview (e.g., Antigravity) and the user wants to view `report.html`, serve the report directory locally (`python3 -m http.server <port> --bind 127.0.0.1 --directory <out-dir>`) and open `http://127.0.0.1:<port>/report.html` in the browser preview instead of relying on shell `open`.

---

## Guardrails & Quality Checks

- **Safety first**: Always include safety warnings for active brake, steering, fuel, overheating, or flashing check-engine issues.
- **Apples-to-apples comparisons**: Ensure every shop is quoted on the exact same service scope (and call out if a quote omits rotors, shop fees, or diagnostic credit).
- **Suspiciously low quotes**: If a quote is more than 25% below the baseline low estimate, explicitly warn the user to verify parts quality (OEM vs. economy), labor inclusions, and hidden shop/disposal fees.
- **No fabricated shop data**: Clearly label any unknown fields (e.g., `BBB: Not Listed`, `Quote: Pending`) rather than inventing ratings, grades, or prices.
- **Clean customer-facing fields**: Never put internal assumptions or reminders (e.g., `"3.5L V6 (confirm if 2.7L)"`) inside `--engine`, `--trim`, or `--title`, because those fields render verbatim into copy-paste RFQ emails and `mailto:` links. Use a clean assumed value (e.g., `"3.5L V6"`) and note the assumption separately in chat.
- **Draft-only outreach**: Never transmit emails or submit third-party web forms on the user's behalf without explicit user action.
- **Disclaimer**: The first time you share a baseline cost estimate, diagnostic likely-causes list, or final shop recommendation in a conversation, add one short line such as: *"⚠️ Estimates and shop data are informational only, not guaranteed, and not professional advice. Verify with the shop and a qualified mechanic; use at your own risk."* Never describe an estimate as a guaranteed price, and never describe a ranking as an endorsement. Generated reports already include the full disclaimer footer. Do not add it to RFQ emails sent to shops.
