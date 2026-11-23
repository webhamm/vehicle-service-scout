# Shop Discovery, Website Enrichment & BBB Research Guide

Use this reference during **Phase 3** to build high-confidence, well-rounded profiles for **5 local auto shops**.

---

## 1. Aim for a Smart 5-Shop Mix

Rather than picking 5 random results, aim for a balanced panel that reveals true market spread:
1. **2–3 highly rated independent local mechanics** (typically best balance of price, craftsmanship, and personal accountability).
2. **1 brand or system specialist** (if relevant — e.g., Honda/Toyota independent specialist, European shop for BMW/VW/Audi, dedicated brake/alignment or transmission shop).
3. **1 reputable regional/national chain or franchised dealer benchmark** (helpful as a transparent price anchor and warranty comparison).

Exclude shops that are permanently closed, mobile-only (unless requested), body/collision-only shops (for mechanical work), or outside the user's max radius unless fewer than 5 local options exist.

---

## 2. Automated Discovery & Website Enrichment First

Run the local scripts before doing manual web searches:

```bash
# Step A: Discover up to 5 shops (uses Google Places API New if GOOGLE_PLACES_API_KEY is set,
# otherwise returns tailored web-search queries).
python3 {baseDir}/scripts/scout.py discover <SESSION_ID> --limit 5 --save

# Step B: Politely scan each shop's own website for contact emails, quote forms,
# ASE/AAA/NAPA/TechNet/Carfax certifications, warranty terms, and published coupons/prices,
# AND print targeted BBB + secondary-review search queries.
python3 {baseDir}/scripts/scout.py enrich-shops <SESSION_ID> --save
```

---

## 3. Safe 2-Tier BBB & Cross-Site Reputation Research

Direct HTTP scraping of `bbb.org` frequently triggers Cloudflare/anti-bot protection. **Never attempt to bypass CAPTCHAs or anti-bot challenges.** Instead, use your built-in **web search** tool with the queries printed by `enrich-shops`:

### BBB Lookup Queries
Run one concise search per shop:
- `site:bbb.org "<Shop Name>" "<City>" "<State>"`
- Fallback if no hit: `"<Shop Name>" "<City>" "Better Business Bureau"`

Extract and record via `scout.py update-shop`:
- **`--bbb-grade`**: `A+`, `A`, `A-`, `B+`, `B`, `B-`, `C+`, `C`, `C-`, `D+`, `D`, `D-`, `F`, or `NR` (Not Rated / Not Listed — treated neutrally, never penalized like an `F`).
- **`--bbb-accredited`**: `true` or `false`
- **`--bbb-complaints`**: Total complaints closed in the last 3 years (if listed)
- **`--bbb-unresolved`**: Unresolved / unanswered complaints (if listed)
- **`--bbb-url`**: Direct BBB profile URL (if found)

### Secondary Review & Trust Signals (No Yelp API Key Needed)
Run targeted web searches to cross-check Google Reviews:
- `"<Shop Name>" "<City>" (RepairPal OR Carfax OR Yelp OR "AAA Approved") reviews`
- Extract secondary rating + review count (`--secondary-source`, `--secondary-rating`, `--secondary-reviews`).
- Record verified trust affiliations via `--certifications` (e.g., `AAA Approved`, `Carfax Top-Rated`, `NAPA AutoCare`, `ASE Certified`) — especially helpful for reputable independent shops whose BBB grade is `NR`.
- Scan review themes for recurring **red flags** (unexpected add-on charges, misdiagnosis, warranty pushback, poor communication) or **green flags** (digital photo inspections, honest "you don't need that yet" feedback, honoring quotes) and add a short note via `--notes`.

### Public Pricing Check (Especially for Routine Maintenance)
For routine jobs (oil changes, tires, batteries, brake specials, alignments), check:
- The shop's own `/specials` or `/coupons` page (already scanned by `enrich-shops`)
- National chain transparent online pricing (if a chain is among the 5 shops)
- If an exact all-in or menu price is publicly published, record it with `scout.py record-quote <SESSION_ID> <SHOP_ID> --status public_price --total <amount>` (while still noting whether shop supplies/environmental fees/tax are extra!).
