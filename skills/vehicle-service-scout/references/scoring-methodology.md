# Scoring Methodology & Weight Profiles

Vehicle Service Scout ranks all 5 shops on a transparent **0–100 composite scale** built from five sub-scores. Every sub-score is displayed individually in both Markdown and HTML reports so the user can see *why* each shop ranked where it did.

---

## 1. Preset Weight Profiles

| Profile | Price | Online Reviews & Certs | BBB Trust | Distance | Responsiveness |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `balanced` *(default)* | **35%** | **25%** | **15%** | **15%** | **10%** |
| `best_price` | **50%** | **20%** | **10%** | **10%** | **10%** |
| `highest_quality` | **20%** | **35%** | **25%** | **10%** | **10%** |
| `closest` | **25%** | **20%** | **10%** | **35%** | **10%** |

### Configurable Quote Responsiveness (`--responsiveness`)

Because not every user cares equally whether a shop responds promptly by email, responsiveness has an explicit importance dial:
- `off` → Weight set to **0%** (remaining four weights are proportionally renormalized to sum to 100%).
- `low` → Weight set to **5%** (others renormalized to 95%).
- `medium` *(default)* → Weight set to **10%** (others renormalized to 90%).
- `high` → Weight set to **20%** (others renormalized to 80%).

---

## 2. Sub-Score Formulas (0–100)

### A. Price Competitiveness (`price_score`)
- Compares a shop's total quoted price (or public menu price) against both the **Cost Baseline** (`baseline_low`, `baseline_expected`, `baseline_high`) and peer quoted shops:
  - Quote near `baseline_low` or below `baseline_expected` (within 75%–100% of expected): **85–100**
  - Quote between `baseline_expected` and `baseline_high`: **65–85**
  - Quote up to 25% above `baseline_high`: **35–65**
  - Quote >25% above `baseline_high` (`overpriced`): **10–35**
  - **Bait-and-switch guardrail (`suspiciously_low`)**: If a quote is `< 75%` of `baseline_low`, score is capped at **78** with an explicit warning badge advising the user to verify parts quality and hidden fees rather than blindly crowning an incomplete quote.
  - Peer adjustment: adds up to ±8 points relative to the median of peer quotes in the session.
  - **Pending / Unquoted shops**: Assigned `price_score = None` (excluded from price-verified winner ranking, displayed in a clearly labeled **Pending / Awaiting Quote** group or scored using a neutral fallback only for quality pre-ranking before quotes arrive).

### B. Online Reputation & Certifications (`reviews_score`)
- Combines Google Reviews and any secondary source (Carfax / RepairPal / Yelp) via review-count-weighted average rating $R$ and total review count $v$.
- Applies **Bayesian smoothing** so a 5.0★ shop with 3 reviews does not unfairly outrank a 4.8★ shop with 600 reviews:
  $$\text{BayesianRating} = \frac{v \cdot R + m \cdot C}{v + m}$$
  with prior weight $m = 25$ and prior mean $C = 4.0$.
- Converts star rating (1.0–5.0) linearly to 0–100: `((BayesianRating - 1.0) / 4.0) * 100`.
- Adds a **certification bonus** (up to `+5` points, capped at `100`): `+2.5` for ASE Blue Seal / AAA Approved / RepairPal Certified, `+1.5` for ASE Certified / NAPA AutoCare / TechNet / Carfax Top-Rated.

### C. BBB Trust & Reliability (`bbb_score`)
- Letter grade baseline:
  - `A+`: 95, `A`: 88, `A-`: 82, `B+`: 75, `B`: 68, `B-`: 60
  - `C+`: 52, `C`: 45, `C-`: 38, `D+`: 30, `D`: 22, `D-`: 15, `F`: 5
  - `NR` / Not Listed / Unknown: **60** (neutral — many small reputable independent mechanics are not BBB-rated).
- **Accreditation bonus**: `+5` if BBB Accredited (capped at `100`).
- **Complaint penalties**:
  - `-12` per unresolved/unanswered complaint.
  - `-2` per closed 3-year complaint beyond 2 complaints (capped at `-20`).

### D. Distance & Convenience (`distance_score`)
- Let $d$ be driving distance in miles and $D_{\max}$ be `max_distance_miles` (default `15.0`):
  - $d \le 1.0$: `100`
  - $1.0 < d \le D_{\max}$: smooth linear decay from `100` down to `30`
  - $D_{\max} < d \le 2 \cdot D_{\max}$: decay from `30` down to `5`
  - $d > 2 \cdot D_{\max}$: `0`
  - Unknown distance: neutral `50`.

### E. Quote Responsiveness (`responsiveness_score`)
- `replied` within 24h (itemized): **100**
- `replied` within 24–48h (itemized): **85**
- `replied` after >48h (itemized): **70**
- `replied` without itemized breakdown (vague lump sum): **-15 penalty**
- `public_price` (transparent online menu): **85**
- `sent` / `drafted` / `not_started` (still awaiting reply): neutral **65** (no penalty until user marks `no_response`)
- `no_response` (silent past follow-up window): **10**
- `declined`: **0**
