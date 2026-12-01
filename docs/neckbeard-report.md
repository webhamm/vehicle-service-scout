# 🔍 vehicle-service-scout

`2026-11-30` · [webhamm/vehicle-service-scout](https://github.com/webhamm/vehicle-service-scout) @ `2ea0b85` · made by neckbeard 2.0.7

**Contents**

1. [How it affects you](#how-it-affects-you): cost, reach, state and live surface at a glance. Carries a judgement: the colours.
2. [What it adds](#what-it-adds): what the plugin loads, injects and may leave on disk, written by code. No judgement.
3. [Where it takes a position](#where-it-takes-a-position): every place it tells the model what to do, by topic, in its own words. No judgement.

---

**1 · Summary · carries a judgement**

## How it affects you

| | Row | In short |
|---|---|---|
| 🟩 | Cost | adds 381 characters to every session, ~95 tokens (381 characters of skill descriptions, 0 agent descriptions, 0 rule files, 0 hook text) |
| 🟩 | Reach | on demand only |
| 🟧 | Leaves state | 4 files write state (to: unknown) |
| 🟩 | Live surface | no hook commands, MCP servers or mods found |
| 🟩 | Read completeness | read in full |

- **Leaves state**: the files are listed in the "State it may leave" card under [What it adds](#what-it-adds).

<details><summary><b>How the colours are set</b></summary>

The colours follow written rules. Each is checked top to bottom, and the first match wins. A row whose input was not read in full is never 🟩.

- Cost: 🟩 under 2,000; 🟨 2,000 to 7,999; 🟧 8,000 to 31,999; 🟥 32,000 and over. Size counts skill and agent descriptions in characters (a skill that sets disable-model-invocation loads only when called by name, so its description is left out), and rule files and hook-injected text in bytes (the dossier's own units), so a total that holds both says "characters and bytes"; text a hook builds at run time counts as at least its known size. Hook text counts twice when hooks reach subagents. An entry that was refused or has no usable size counts as 0.
- Reach: 🟥 a hook and hooks reach subagents; 🟨 a hook, a Claude Code mod or a rule file (every main session); 🟩 neither (on demand only).
- Leaves state: 🟧 one or more files in which the scan sees a write, with where each goes; 🟨 no write seen but a file mentions a home or config path, or nothing found and the scan was partial or failed; 🟩 nothing found by a full scan. device: a write to a device, such as the null device, not to a file. unknown: a write whose target this scan can't work out from the code's text.
- Live surface: 🟥 a hook or MCP command runs ssh, mosh, telnet, rsh, rlogin (each a remote shell); 🟧 any MCP server, any Claude Code mod, a hook running curl, wget, nc or holding an http:// or https:// URL, or a hook command too long to read; 🟨 any hook command; 🟩 none. A command word is the first word of each piece, cut at newlines and at | && || ; & outside quotes, after NAME=value words, by basename; an MCP server's command is compared by its first word and each of its args whole, by basename. The scan does not search inline code (bash -c, node -e), hook script bodies, or commands behind a wrapper (sudo, timeout, command, nohup, exec, xargs, ( ), { }, !, $( ) or backticks).
- Read completeness: 🟩 read in full; 🟨 partly read; 🟥 something unread.

</details>

---

**2 · Facts · written by code · no judgement**

## What it adds

🟢 read in full · 🟡 partly read · 🔴 something unread · the State card shows its summary row's colour

<details><summary>🟢 <b>Injects</b> · 1 skill · ~3019 tokens on demand · ~381 chars of skill descriptions every session · hook text read in full</summary>

- Skills:
  - vehicle-service-scout: description every session (381 chars); the file on demand (12079 bytes, ~3019 tokens)
- Rule files: none
- Hook-injected text: none

</details>

<details><summary>🟢 <b>Hooks</b> · 0 hooks · read in full</summary>

- Hooks: none

</details>

<details><summary>🟢 <b>Subagents and commands</b> · no agents · 0 commands</summary>

- Agents: none
- Commands: none

</details>

<details><summary>🟧 <b>State it may leave</b> · 4 files write state</summary>

- Writes (4):
  - install.sh (to: unknown); also names: home folder
  - skills/vehicle-service-scout/scripts/geo.py (to: unknown)
  - skills/vehicle-service-scout/scripts/models.py (to: unknown)
  - skills/vehicle-service-scout/scripts/scout.py (to: unknown)

</details>

<details><summary>🟢 <b>Reaches outside the session</b> · no MCP servers</summary>

- MCP servers: none

</details>

<details><summary>🟢 <b>Source</b> · generic-pack · vehicle-service-scout · commit 2ea0b85 · no marketplace</summary>

- Kind: generic-pack
- Name: vehicle-service-scout
- Version: no version
- plugin.json: not applicable
- Marketplace: not applicable
- Commit: 2ea0b85

</details>

Load timing is how Claude Code loads skills, not measured here. Tokens are estimated as bytes / 4; where the inventory fell back to a character count, "bytes" counts characters.

---

**3 · Positions · the plugin's own words · no judgement**

## Where it takes a position

> Read from the plugin's instruction files (skills, commands, agents, rule files) and from the template text of hooks that build their output at run time. Text a hook injects from elsewhere, or builds in code, is not quoted. Topics come from a fixed list, grouped by code, with no judgement.

<details><summary><b>Persona and activation</b> · 1 · "**Overheating / Cooling** | Overheats at idle/traffic or at…"</summary>

- "**Overheating / Cooling** | Overheats at idle/traffic or at highway speed? Heater blows cold? Visible coolant loss? | Low coolant / leak (radiator, hose, water pump), stuck thermostat, failed cooling…" [`skills/vehicle-service-scout/references/diagnostic-triage.md:58`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L58)

</details>

<details><summary><b>Asking vs proceeding</b> · 9 · "**Collect core details** (ask only what is missing):"</summary>

- "**Collect core details** (ask only what is missing):" [`skills/vehicle-service-scout/SKILL.md:39`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L39)
- "**Routine Maintenance** (oil change, tire rotation/replacement, brake pads/rotors, battery, filters, spark plugs, fluid flush, alignment, 30k/60k/90k factory service): **Skip diagnostic questioning.*…" [`skills/vehicle-service-scout/SKILL.md:51`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L51)
- "Read \[scoring-methodology.md\](./references/scoring-methodology.md) if the user asks how scores are computed." [`skills/vehicle-service-scout/SKILL.md:140`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L140)
- "**Clean customer-facing fields**: Never put internal assumptions or reminders (e.g., \`"3.5L V6 (confirm if 2.7L)"\`) inside \`--engine\`, \`--trim\`, or \`--title\`, because those fields render verbatim int…" [`skills/vehicle-service-scout/SKILL.md:164`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L164)
- "If the user's request clearly falls into routine or preventive maintenance with no unexplained symptoms, **do not ask diagnostic symptom questions**." [`skills/vehicle-service-scout/references/diagnostic-triage.md:9`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L9)
- "Factory Interval (30k / 60k / 90k / 100k) | Ask for exact checklist items rather than "60k package" so shops don't pad with unnecessary flushes" [`skills/vehicle-service-scout/references/diagnostic-triage.md:21`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L21)
- "Ask only **2–4 focused clarifying questions** relevant to the symptom:" [`skills/vehicle-service-scout/references/diagnostic-triage.md:48`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L48)
- "Because an unverified symptom could have 2–3 root causes, avoid asking shops to blindly replace an unconfirmed part unless the user is certain:" [`skills/vehicle-service-scout/references/diagnostic-triage.md:64`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L64)
- "**Standardized Diagnostic Scope**: Ask each shop for:" [`skills/vehicle-service-scout/references/diagnostic-triage.md:66`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L66)

</details>

<details><summary><b>Scope and size of changes</b> · 5 · "All helper scripts live under `{baseDir}/scripts/` and requ…"</summary>

- "All helper scripts live under \`{baseDir}/scripts/\` and require only Python 3 (standard library)." [`skills/vehicle-service-scout/SKILL.md:26`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L26)
- "Check for any public menu pricing (especially for routine services like oil changes, batteries, tires, or alignments) and record it with \`--status public_price\` + total price." [`skills/vehicle-service-scout/SKILL.md:96`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L96)
- "Remind the user which shops already have public menu prices vs. which need a quote request sent." [`skills/vehicle-service-scout/SKILL.md:113`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L113)
- "**Vibration / Noise Driving** | Speed-dependent (e.g., 55–70 mph) vs. RPM-dependent? Changes when turning left vs. right? | Tire imbalance, cupped tire, bent rim, failing wheel bearing (hums louder t…" [`skills/vehicle-service-scout/references/diagnostic-triage.md:56`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L56)
- "For routine jobs (oil changes, tires, batteries, brake specials, alignments), check:" [`skills/vehicle-service-scout/references/shop-research-guide.md:59`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L59)

</details>

<details><summary><b>Tests</b> · 1 · "**No-Start / Slow Crank** | Rapid clicking, single loud cli…"</summary>

- "**No-Start / Slow Crank** | Rapid clicking, single loud click, silence, or cranks normally without firing? Dashboard lights dim? Battery age? | Weak/dead battery, corroded terminals, failing starter …" [`skills/vehicle-service-scout/references/diagnostic-triage.md:53`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L53)

</details>

<details><summary><b>Reviews and audits</b> · 7 · "If `GOOGLE_PLACES_API_KEY` is configured, this fetches oper…"</summary>

- "If \`GOOGLE_PLACES_API_KEY\` is configured, this fetches operational local shops, ratings, review counts, coordinates, phone numbers, hours, and websites and saves them to the session." [`skills/vehicle-service-scout/SKILL.md:86`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L86)
- "Outputs structured queries for **BBB (\`site:bbb.org\`)** and secondary review sources (**Carfax / RepairPal / Yelp**)." [`skills/vehicle-service-scout/SKILL.md:93`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L93)
- "Combines Google Reviews and any secondary source (Carfax / RepairPal / Yelp) via review-count-weighted average rating $R$ and total review count $v$." [`skills/vehicle-service-scout/references/scoring-methodology.md:39`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L39)
- "Run targeted web searches to cross-check Google Reviews:" [`skills/vehicle-service-scout/references/shop-research-guide.md:52`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L52)
- "\`"&lt;Shop Name>" "&lt;City>" (RepairPal OR Carfax OR Yelp OR "AAA Approved") reviews\`" [`skills/vehicle-service-scout/references/shop-research-guide.md:53`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L53)
- "Extract secondary rating + review count (\`--secondary-source\`, \`--secondary-rating\`, \`--secondary-reviews\`)." [`skills/vehicle-service-scout/references/shop-research-guide.md:54`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L54)
- "Scan review themes for recurring **red flags** (unexpected add-on charges, misdiagnosis, warranty pushback, poor communication) or **green flags** (digital photo inspections, honest "you don't need t…" [`skills/vehicle-service-scout/references/shop-research-guide.md:56`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L56)

</details>

<details><summary><b>Models and subagents</b> · 1 · "Review top **NHTSA owner complaint categories** for that Ye…"</summary>

- "Review top **NHTSA owner complaint categories** for that Year/Make/Model to spot common known failures (and potential extended warranty / TSB coverage)." [`skills/vehicle-service-scout/references/diagnostic-triage.md:42`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L42)

</details>

<details><summary><b>Replies and reporting</b> · 5 · "**Always check recalls output.** If an open NHTSA safety re…"</summary>

- "**Always check recalls output.** If an open NHTSA safety recall matches the user's issue, tell them immediately — dealership recall repairs are **free ($0)**." [`skills/vehicle-service-scout/SKILL.md:62`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L62)
- "Present the Markdown summary table, baseline sanity-check flags (e.g., \`great_deal\`, \`fair\`, \`suspiciously_low\`, \`overpriced\`), top recommendation + runner-up, and the path to the interactive \`report…" [`skills/vehicle-service-scout/SKILL.md:153`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L153)
- "**Disclaimer**: The first time you share a baseline cost estimate, diagnostic likely-causes list, or final shop recommendation in a conversation, add one short line such as: *"⚠️ Estimates and shop d…" [`skills/vehicle-service-scout/SKILL.md:166`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L166)
- "\`sent\` / \`drafted\` / \`not_started\` (still awaiting reply): neutral **65** (no penalty until user marks \`no_response\`)" [`skills/vehicle-service-scout/references/scoring-methodology.md:70`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L70)
- "\`no_response\` (silent past follow-up window): **10**" [`skills/vehicle-service-scout/references/scoring-methodology.md:71`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L71)

</details>

<details><summary><b>State and files</b> · 2 · "**Symptom / Unknown Issue** (noises, warning lights/OBD-II …"</summary>

- "**Symptom / Unknown Issue** (noises, warning lights/OBD-II codes, leaks, vibrations, overheating, electrical/starting trouble, poor performance): Read \[diagnostic-triage.md\](./references/diagnostic-t…" [`skills/vehicle-service-scout/SKILL.md:52`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L52)
- "\`site:bbb.org "&lt;Shop Name>" "&lt;City>" "&lt;State>"\`" [`skills/vehicle-service-scout/references/shop-research-guide.md:41`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L41)

</details>

<details><summary><b>Network</b> · 3 · "`GOOGLE_PLACES_API_KEY` *(optional)*: Enables automated loc…"</summary>

- "\`GOOGLE_PLACES_API_KEY\` *(optional)*: Enables automated local shop search, ratings, review snippets, coordinates, phone numbers, and website URLs via Google Places API (New). Without it, the workflow…" [`skills/vehicle-service-scout/SKILL.md:30`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L30)
- "**Interactive preview**: When running in an agent environment with a browser preview (e.g., Antigravity) and the user wants to view \`report.html\`, serve the report directory locally (\`python3 -m http…" [`skills/vehicle-service-scout/SKILL.md:154`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L154)
- "Direct HTTP scraping of \`bbb.org\` frequently triggers Cloudflare/anti-bot protection. **Never attempt to bypass CAPTCHAs or anti-bot challenges.** Instead, use your built-in **web search** tool with …" [`skills/vehicle-service-scout/references/shop-research-guide.md:37`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L37)

</details>

<details><summary><b>Safety and permissions</b> · 1 · "**Flashing Check Engine Light (CEL)**: Indicates active sev…"</summary>

- "**Flashing Check Engine Light (CEL)**: Indicates active severe misfire that can rapidly destroy the catalytic converter or cause sudden stalling." [`skills/vehicle-service-scout/references/diagnostic-triage.md:32`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L32)

</details>

<details><summary><b>other</b> · 33 · "**Disclaimer:** This skill is provided "as is" with no guar…"</summary>

- "**Disclaimer:** This skill is provided "as is" with no guarantees of any kind." [`skills/vehicle-service-scout/SKILL.md:24`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L24)
- "Prices, estimates, shop data, recall data, and diagnostic suggestions are informational only and may be wrong or out of date." [`skills/vehicle-service-scout/SKILL.md:24`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L24)
- "See the **Disclaimer** guardrail below for when to show this to the user." [`skills/vehicle-service-scout/SKILL.md:24`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L24)
- "Use at your own risk; the authors accept no liability for any loss, damage, or injury arising from its use." [`skills/vehicle-service-scout/SKILL.md:24`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L24)
- "**Service Request or Symptoms**: What the user needs done or what problem they're experiencing." [`skills/vehicle-service-scout/SKILL.md:42`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L42)
- "Whether **shop quote responsiveness** should affect rankings (\`off\`, \`low\`, \`medium\` \[default\], or \`high\`)." [`skills/vehicle-service-scout/SKILL.md:45`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L45)
- "**Initialize the session & check free NHTSA Recalls**:" [`skills/vehicle-service-scout/SKILL.md:53`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L53)
- "Compute a transparent local baseline cost (\`low\` / \`expected\` / \`high\`) using the built-in catalog plus any vehicle-specific parts pricing or local labor rates you look up via web search:" [`skills/vehicle-service-scout/SKILL.md:68`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L68)
- "Read \[shop-research-guide.md\](./references/shop-research-guide.md) when gathering shop quality & BBB signals." [`skills/vehicle-service-scout/SKILL.md:80`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L80)
- "If no key is set, the command prints tailored web-search queries. Run web search to identify 5 well-matched local shops (aim for a mix of highly rated independent shops, a make/system specialist if r…" [`skills/vehicle-service-scout/SKILL.md:87`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L87)
- "**Enrich shops automatically from their own websites + build BBB search plan**:" [`skills/vehicle-service-scout/SKILL.md:88`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L88)
- "Run the generated BBB queries (\`site:bbb.org "&lt;Shop Name>" "&lt;City>"\`) to collect BBB letter grade (\`A+\`–\`F\`), accreditation (\`yes/no\`), 3-year complaints, and unresolved complaints. Never attempt to …" [`skills/vehicle-service-scout/SKILL.md:95`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L95)
- "Never send emails automatically. Present the drafted emails, web-form snippets, and \`mailto:\` links cleanly to the user." [`skills/vehicle-service-scout/SKILL.md:112`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L112)
- "**Run the weighted scorer** using the user's preferences:" [`skills/vehicle-service-scout/SKILL.md:142`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L142)
- "**Safety first**: Never skip safety warnings for active brake, steering, fuel, overheating, or flashing check-engine issues." [`skills/vehicle-service-scout/SKILL.md:160`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L160)
- "**No fabricated shop data**: Clearly label any unknown fields (e.g., \`BBB: Not Listed\`, \`Quote: Pending\`) rather than inventing ratings, grades, or prices." [`skills/vehicle-service-scout/SKILL.md:163`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L163)
- "**Draft-only outreach**: Never transmit emails or submit third-party web forms on the user's behalf without explicit user action." [`skills/vehicle-service-scout/SKILL.md:165`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/SKILL.md#L165)
- "Use this reference during **Phase 1** to decide whether to skip straight to standardized service scoping or guide the user through safe diagnostic triage." [`skills/vehicle-service-scout/references/diagnostic-triage.md:3`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L3)
- "Brake Pads / Rotors | Front, rear, or all four? Pads only or pads + rotors?" [`skills/vehicle-service-scout/references/diagnostic-triage.md:14`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L14)
- "Before shopping quotes for a symptom-based issue, check for immediate safety hazards." [`skills/vehicle-service-scout/references/diagnostic-triage.md:27`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L27)
- "Always run \`scout.py recalls &lt;SESSION_ID>\` for symptom-based requests:" [`skills/vehicle-service-scout/references/diagnostic-triage.md:40`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L40)
- "**Check Engine Light (steady)** | Any OBD-II code(s)? Rough idle, stalling, or normal driving? Recently refueled? | Loose gas cap, O2 sensor, ignition coil/plug misfire, EVAP purge valve, catalytic c…" [`skills/vehicle-service-scout/references/diagnostic-triage.md:52`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L52)
- "**A/C Blows Warm** | Warm all the time or only at idle? Compressor clutch engaging? Blower fan strong? | Refrigerant leak / low charge, failing A/C compressor, bad condenser fan, blend door actuator …" [`skills/vehicle-service-scout/references/diagnostic-triage.md:57`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/diagnostic-triage.md#L57)
- "\`off\` → Weight set to **0%** (remaining four weights are proportionally renormalized to sum to 100%)." [`skills/vehicle-service-scout/references/scoring-methodology.md:19`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L19)
- "\`low\` → Weight set to **5%** (others renormalized to 95%)." [`skills/vehicle-service-scout/references/scoring-methodology.md:20`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L20)
- "\`medium\` *(default)* → Weight set to **10%** (others renormalized to 90%)." [`skills/vehicle-service-scout/references/scoring-methodology.md:21`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L21)
- "\`high\` → Weight set to **20%** (others renormalized to 80%)." [`skills/vehicle-service-scout/references/scoring-methodology.md:22`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L22)
- "**Pending / Unquoted shops**: Assigned \`price_score = None\` (excluded from price-verified winner ranking, displayed in a clearly labeled **Pending / Awaiting Quote** group or scored using a neutral f…" [`skills/vehicle-service-scout/references/scoring-methodology.md:36`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/scoring-methodology.md#L36)
- "Use this reference during **Phase 3** to build high-confidence, well-rounded profiles for **5 local auto shops**." [`skills/vehicle-service-scout/references/shop-research-guide.md:3`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L3)
- "Run the local scripts before doing manual web searches:" [`skills/vehicle-service-scout/references/shop-research-guide.md:20`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L20)
- "Run one concise search per shop:" [`skills/vehicle-service-scout/references/shop-research-guide.md:40`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L40)
- "Fallback if no hit: \`"&lt;Shop Name>" "&lt;City>" "Better Business Bureau"\`" [`skills/vehicle-service-scout/references/shop-research-guide.md:42`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L42)
- "**\`--bbb-grade\`**: \`A+\`, \`A\`, \`A-\`, \`B+\`, \`B\`, \`B-\`, \`C+\`, \`C\`, \`C-\`, \`D+\`, \`D\`, \`D-\`, \`F\`, or \`NR\` (Not Rated / Not Listed — treated neutrally, never penalized like an \`F\`)." [`skills/vehicle-service-scout/references/shop-research-guide.md:45`](https://github.com/webhamm/vehicle-service-scout/blob/2ea0b85/skills/vehicle-service-scout/references/shop-research-guide.md#L45)

</details>

No reader's rules were read: this report lists facts only and carries no verdict.
