# Vehicle Service Scout 🔧

[![neckbeard report](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fwebhamm%2Fvehicle-service-scout%2FHEAD%2Fdocs%2Fneckbeard-badge.json)](docs/neckbeard-report.md)

An AI **Agent Skill + Local CLI + Interactive HTML Report Generator** that helps you diagnose vehicle issues (or skip straight to scoping for routine maintenance), check free NHTSA open safety recalls, estimate fair baseline repair costs (**parts + labor + shop supplies + environmental fees + tax**), compare **5 local auto shops** (Google Places, shop websites, online reviews, BBB info, distance, and toggleable quote responsiveness), and generate draft-only quote request emails.

Built on the open `SKILL.md` standard with **zero third-party Python dependencies** (Python 3.10+ stdlib only), so it runs cleanly in **Claude Code**, **Gemini (Antigravity & Gemini CLI)**, **OpenClaw**, or standalone from your terminal.

> [!WARNING]
> **No guarantees. Use at your own risk.** Prices, cost estimates, shop details, ratings, recall data, and diagnostic suggestions are informational only and may be incomplete, outdated, or wrong. This is not professional mechanical, legal, or financial advice. Always verify with the shop and a qualified mechanic. The authors accept no liability for any loss, damage, or injury arising from use. See the full [Disclaimer](#disclaimer).

---

## Features

- **Routine Maintenance vs. Diagnostic Triage**: Skips unnecessary questions for routine jobs (oil change, brakes, tires, battery, spark plugs, alignments, fluids) and runs a structured safety-first diagnostic triage when symptoms or OBD-II codes are reported.
- **Free NHTSA Vehicle Intelligence (`api.nhtsa.gov`)**: Zero-key VIN decoding, **open safety recall checks** (catching free `$0` dealership recall repairs before you pay out-of-pocket), and owner complaint patterns.
- **Baseline Cost Guestimate Engine**: Built-in catalog of 29 common services with regional hourly labor benchmarks, parts markup, shop supplies caps, environmental/disposal fees (oil, coolant, tires, EPA 609 refrigerant, battery, brake hazardous waste), diagnostic fees, and sales tax — plus automatic sanity checks (`great_deal`, `fair`, `suspiciously_low`, `above_market`, `overpriced`).
- **Google Places API (New) + Shop Website Enricher**:
  - Uses `GOOGLE_PLACES_API_KEY` *(optional)* to pull verified local shops, ratings, review counts, recent review snippets, coordinates, phone numbers, hours, and websites — or seamlessly falls back to agent web search if unset.
  - Politely scans each shop's own website to extract **contact emails**, **quote-form URLs**, **certifications** (ASE / ASE Blue Seal, AAA Approved, NAPA AutoCare, TechNet, RepairPal, Carfax Top-Rated), **warranty terms**, and **published coupons**.
  - Generates targeted **BBB (`site:bbb.org`)** and secondary review queries (Carfax / RepairPal / Yelp / AAA) for safe agent web search without attempting to bypass anti-bot gates.
- **Draft-Only RFQ Outreach & Reply Tracking**: Generates copy-paste emails, short web-form snippets, `mailto:` links, and 48-hour follow-ups. Tracks `drafted` → `sent` → `replied` / `no_response` / `public_price` and includes a pasted-reply parser.
- **Weighted Multi-Factor Scoring & Interactive Dashboard**: Combines Price, Bayesian-smoothed Reviews + Certifications, BBB Trust, Distance, and **toggleable Quote Responsiveness** (`off` / `low` / `medium` / `high`). Outputs both Markdown and a single-file interactive `report.html` with live weight sliders.

---

## Installation

First, clone this repository:

```bash
git clone https://github.com/webhamm/vehicle-service-scout.git
cd vehicle-service-scout
```

> **Tip:** Add `--copy` to any `./install.sh` command below if you want a standalone copy instead of a symlink, or `--dry-run` to preview first. Add `--bin` to also link `vehicle-scout` into `~/.local/bin`.

### 1. Claude Code

Install globally into `~/.claude/skills/vehicle-service-scout` (available in all projects):

```bash
./install.sh --claude --bin
```

*(For a single project only, copy `skills/vehicle-service-scout` into `<your-project>/.claude/skills/vehicle-service-scout`.)*

**Use in Claude Code:**
- Start a session and run `/vehicle-service-scout` or ask naturally, e.g.:
  > *"Use vehicle-service-scout to compare 5 shops near 47630 for front brakes on my 2020 Toyota Tacoma."*

---

### 2. Gemini (Antigravity & Gemini CLI)

Install globally for both **Gemini CLI** (`~/.gemini/skills/vehicle-service-scout`) and **Antigravity** (`~/.gemini/config/skills/vehicle-service-scout`):

```bash
./install.sh --gemini --bin
```

*(For a single project only, copy `skills/vehicle-service-scout` into `<your-project>/.agents/skills/vehicle-service-scout` for Antigravity, or `<your-project>/.gemini/skills/vehicle-service-scout` for Gemini CLI.)*

**Use in Gemini / Antigravity:**
- Invoke `/vehicle-service-scout` or describe your vehicle, ZIP code, and maintenance/symptoms directly in chat.

---

### 3. OpenClaw

Install the self-contained skill bundle into `~/.openclaw/workspace/skills/vehicle-service-scout`:

```bash
./install.sh --openclaw
# Or copy instead of symlinking:
./install.sh --openclaw --copy
```

**Verify & use in OpenClaw:**
```bash
openclaw skills list
```
Then trigger it in chat with `/skill vehicle-service-scout` or by asking to compare local auto shops.

---

### 4. Install Everything at Once

Install for Claude Code, Gemini (CLI + Antigravity), OpenClaw, and `~/.local/bin/vehicle-scout`:

```bash
./install.sh --all
```

---

## Optional: Google Places API (New) Setup

The skill works out-of-the-box with **zero API keys** (falling back to agent web search), but adding a **Google Places API (New)** key enables instant 1-call local shop discovery with coordinates, ratings, review snippets, phone numbers, hours, and websites.

1. Open [Google Cloud Console](https://console.cloud.google.com/), create or select a project, and link a billing account.
   - *Pricing note:* Google Maps Platform provides **1,000 free calls/month** on the Text Search (New) Enterprise + Atmosphere tier. Since `discover` uses 1 call per search, normal personal use stays at **$0/month**.
2. Go to **APIs & Services → Library**, search for **Places API (New)**, and click **Enable**.
3. Go to **APIs & Services → Credentials → + Create Credentials → API key**.
4. Click **Edit API key** and restrict it to **only `Places API (New)`**.
5. Save your key in any of these locations (`scout.py` auto-loads them without overriding exported shell variables):
   - `~/.vehicle-service-scout/.env` *(recommended — shared across Claude, Gemini, and CLI)*:
     ```bash
     mkdir -p ~/.vehicle-service-scout
     echo 'GOOGLE_PLACES_API_KEY="AIza..."' > ~/.vehicle-service-scout/.env
     ```
   - `~/.openclaw/.env` *(for OpenClaw)*
   - `./.env` *(repo-local, gitignored)*

---

## Privacy & Network Access

This section describes how Vehicle Service Scout is **designed** to handle your data, as the code in this repository is written. It states our intent, not a guarantee. A modified copy of the code, a third-party fork, a compromised dependency or computer, your AI assistant, or another program on your system could behave differently. Review the code yourself if this matters to you, and see the [Disclaimer](#disclaimer).

As written, the tool is designed to run locally on your machine. It has no server of its own, no accounts, no telemetry, and no analytics. It is designed to contact only the public services below, and only when you run the command that needs them.

| Command | Service contacted | What is sent |
|---|---|---|
| `init` (unless you pass `--lat`/`--lon` or `--no-geocode`) and `discover` | OpenStreetMap Nominatim (`nominatim.openstreetmap.org`) | The location you entered, such as a ZIP code or city. Results are cached locally so each location is looked up once. |
| `discover` (only if a Google Places key is set) | Google Places API (`places.googleapis.com`) | Your API key, a search such as *"auto repair mechanic shop Toyota near 47630"*, and approximate coordinates for that location. |
| `recalls` | NHTSA (`api.nhtsa.gov`) | Vehicle year, make, and model. |
| `decode-vin` | NHTSA vPIC (`vpic.nhtsa.dot.gov`) | The VIN you provide. |
| `enrich-shops` | Each listed shop's own website | Normal page requests for the shop's homepage and up to 2 related pages (such as `/contact`), identified as `VehicleServiceScout/1.0`. |

**How your Google Places API key is handled**

- It is optional. Without it, shop discovery falls back to your AI agent's own web search.
- It is read from the `GOOGLE_PLACES_API_KEY` environment variable or a `.env` file (`./.env` in the folder you run from, `~/.vehicle-service-scout/.env`, or `~/.openclaw/.env`). The loader is written not to override values already set in your environment.
- The code is written to send it only to the fixed Google endpoint `https://places.googleapis.com/v1/places:searchText`, over HTTPS, in the `X-Goog-Api-Key` request header rather than in a URL.
- The code is not designed to log, print, or write it to session files or reports, or to send it anywhere else.
- `.env` is listed in `.gitignore` and `.clawhubignore` so it is left out of commits and the published skill bundle, as long as those files are used as intended.
- Prefer the `.env` file over the `--google-api-key` flag: a key typed on the command line can end up in your shell history.
- Restrict the key to **Places API (New)** in Google Cloud Console (step 4 above) to limit what it can be used for if it leaks.

**What the tool is designed to keep on your machine**

- Sessions (vehicle, service, shops, and quotes) are saved as JSON in `~/.vehicle-service-scout/sessions/`, or in `VEHICLE_SCOUT_DATA_DIR` if set.
- Geocoding results are cached in `~/.vehicle-service-scout/geocode_cache.json`.
- Reports are written to the `--out-dir` folder you choose (default `./reports`).
- Quote-request emails are **drafts only**. The tool is not designed to send email or submit web forms. Your name, phone, and email are intended to appear only in the drafts you copy and send yourself.

These files are stored as plain, unencrypted files. Anything else on your computer with access to your user folder, such as backup or sync software, can read them.

When you use the skill inside an AI assistant (Claude Code, Gemini, OpenClaw, and others), the details you share in chat are also handled by that assistant's provider under its own privacy terms.

---

## Standalone Local CLI Example

Requires only Python 3.10+ (standard library only):

```bash
# 1. Initialize a session (routine or diagnostic)
vehicle-scout init --year 2020 --make Toyota --model Tacoma --mileage 62000 \
  --location "47630" --mode routine --catalog-key spark_plugs_v6 \
  --session-id tacoma-plugs --oem-parts

# 2. Check free NHTSA safety recalls & owner complaint patterns
vehicle-scout recalls tacoma-plugs

# 3. Compute fair baseline cost (parts + labor + shop supplies + environmental fees + tax)
vehicle-scout estimate tacoma-plugs --shop-type independent

# 4. Discover 5 local shops (uses GOOGLE_PLACES_API_KEY if set, otherwise outputs search queries)
vehicle-scout discover tacoma-plugs --limit 5 --save

# 5. Scan shop websites for emails, quote forms, ASE/AAA certs, warranty & get BBB search queries
vehicle-scout enrich-shops tacoma-plugs --save

# 6. Draft copy-paste RFQ emails, short web forms, & mailto: links
vehicle-scout draft-rfqs tacoma-plugs --customer-name "Alex"

# 7. Record quotes as replies arrive (or mark non-responders)
vehicle-scout record-quote tacoma-plugs <shop-id> --total 485 --parts 170 --labor 275 --env-fees 6 --supplies 18 --tax 16 --response-hours 4
vehicle-scout mark-status tacoma-plugs <silent-shop-id> --status no_response

# 8. Score and generate Markdown + interactive HTML comparison dashboard
vehicle-scout score tacoma-plugs --profile balanced --responsiveness medium
vehicle-scout report tacoma-plugs --out-dir ./reports/tacoma-plugs --open
```

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Disclaimer

**Use at your own risk. No guarantees on prices or anything else. No liability.**

Vehicle Service Scout (the skill, CLI, scripts, data files, and any reports it produces) is provided **"AS IS" and "AS AVAILABLE," without warranty of any kind**, express or implied. That includes, without limitation, any warranty of accuracy, completeness, timeliness, merchantability, fitness for a particular purpose, or non-infringement.

- **Prices are estimates, not quotes.** Baseline costs, labor rates, parts prices, shop supplies, environmental fees, taxes, and labels such as `great_deal`, `fair`, or `overpriced` are rough approximations based on generic benchmarks. Real prices vary by vehicle, region, shop, parts choice, and date. Only a written quote from a shop reflects what you will actually pay.
- **Not professional advice.** Diagnostic triage, likely causes, DIY pre-checks, and safety red-flag guidance are general information. They do not replace an in-person inspection by a qualified mechanic. If a safety problem is possible (brakes, steering, overheating, fuel leaks, a flashing check-engine light), do not drive the vehicle.
- **Third-party data may be wrong or stale.** Shop listings, ratings, reviews, BBB information, certifications, warranty terms, coupons, contact details, distances, and NHTSA recall and complaint data come from third parties (Google, shop websites, BBB, NHTSA, and others) and from automated parsing that can misread pages. None of it is independently verified. Confirm recall status with a dealer or at [nhtsa.gov/recalls](https://www.nhtsa.gov/recalls).
- **No endorsement or affiliation.** Rankings and scores come from a configurable algorithm. They are not a recommendation or endorsement of any business. This project is not affiliated with Google, NHTSA, BBB, any certification body, or any shop it lists.
- **AI agents can make mistakes.** When run inside an AI assistant, output can contain errors or invented details. Check everything before you rely on it, and review every drafted email before you send it.
- **You are responsible for your own use.** That covers your decisions and repairs, any API charges and terms of service (including Google Cloud billing), and compliance with the terms of any website you access.

**Limitation of liability.** To the maximum extent permitted by applicable law, the authors and contributors are not liable for any direct, indirect, incidental, special, consequential, or exemplary damages arising out of or related to the use of, or inability to use, this software or its output. This includes vehicle damage, personal injury, financial loss, overpayment, lost time, or lost data, and applies even if the authors were advised such damages were possible. By using Vehicle Service Scout, you accept these terms.

---

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Christopher Hamm.
