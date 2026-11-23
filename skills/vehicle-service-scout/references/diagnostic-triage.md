# Diagnostic Triage & Routine Maintenance Protocol

Use this reference during **Phase 1** to decide whether to skip straight to standardized service scoping or guide the user through safe diagnostic triage.

---

## 1. Routine Maintenance Fast-Path (Skip Diagnosis)

If the user's request clearly falls into routine or preventive maintenance with no unexplained symptoms, **do not ask diagnostic symptom questions**. Confirm the exact spec and go straight to baseline estimation:

| Service | Quick Spec Check Before Quoting |
| :--- | :--- |
| Oil & Filter Change | Full synthetic vs. blend; oil capacity (quarts) |
| Brake Pads / Rotors | Front, rear, or all four? Pads only or pads + rotors? |
| Tires | Size (`215/55R17`), quantity (2 vs. 4), mount/balance + TPMS reset, alignment needed? |
| Battery Replacement | Group size / AGM vs. flooded; BMS/battery registration required (common on BMW/Audi/Ford/Mazda)? |
| Fluid Flushes (Coolant, Transmission, Brake, Differential) | Drain-and-fill vs. full exchange; OEM-spec fluid required (especially CVT/ATF)? |
| Spark Plugs / Tune-Up | 4-cyl vs. V6/V8 (transverse V6 rear bank often adds significant labor) |
| Cabin & Engine Air Filters | Confirm if DIY-friendly first (usually 5–10 min DIY for $20–$35 vs. $90–$140 at a shop) |
| Wheel Alignment | 2-wheel vs. 4-wheel alignment; ADAS calibration needed? |
| Factory Interval (30k / 60k / 90k / 100k) | Ask for exact checklist items rather than "60k package" so shops don't pad with unnecessary flushes |

---

## 2. Safety Red-Flag Screening (Check FIRST for Symptoms)

Before shopping quotes for a symptom-based issue, check for immediate safety hazards. If any apply, **advise stopping the vehicle / towing to a shop** rather than driving around for estimates:

- **Brakes**: Spongy/sinking pedal to the floor, complete loss of braking power, red `BRAKE` warning light with low fluid, or loud metal-on-metal grinding.
- **Overheating**: Temperature gauge in red zone, steam from under hood, or coolant gushing.
- **Oil Pressure**: Red oil-can warning light (not maintenance reminder) or loud metallic knocking from engine.
- **Flashing Check Engine Light (CEL)**: Indicates active severe misfire that can rapidly destroy the catalytic converter or cause sudden stalling.
- **Fuel / Exhaust Smell**: Strong raw gasoline odor or exhaust fumes entering the cabin.
- **Steering / Suspension Failure**: Sudden loss of power steering, violent front-end wobble, severe clunking/wheel play, or loud roaring wheel bearing.

---

## 3. NHTSA Recall & Known-Issue Cross-Check

Always run `scout.py recalls <SESSION_ID>` for symptom-based requests:
- If an **open safety recall** relates to the reported component (e.g., fuel pump, starter, alternator, ABS module, steering rack, airbag, transmission), highlight it prominently — recall repairs are performed **free at any franchised dealer**.
- Review top **NHTSA owner complaint categories** for that Year/Make/Model to spot common known failures (and potential extended warranty / TSB coverage).

---

## 4. Targeted Symptom Triage Matrix

Ask only **2–4 focused clarifying questions** relevant to the symptom:

| Symptom Family | High-Signal Questions | Common Likely Causes | Low-Cost Pre-Checks |
| :--- | :--- | :--- | :--- |
| **Check Engine Light (steady)** | Any OBD-II code(s)? Rough idle, stalling, or normal driving? Recently refueled? | Loose gas cap, O2 sensor, ignition coil/plug misfire, EVAP purge valve, catalytic converter, MAF sensor | Free OBD-II code scan at AutoZone / O'Reilly / Advance Auto Parts |
| **No-Start / Slow Crank** | Rapid clicking, single loud click, silence, or cranks normally without firing? Dashboard lights dim? Battery age? | Weak/dead battery, corroded terminals, failing starter motor, alternator not charging, fuel pump | Free battery + alternator load test at parts store; check battery voltage (~12.6V off, ~13.8–14.4V running) |
| **Brake Noise / Vibration** | High-pitched squeal vs. grinding? Pulsation in brake pedal or steering wheel at highway speeds? Front or rear? | Worn brake pads (wear indicator), warped rotors, sticking caliper slide pins, seized caliper | Visual peek through wheel spokes for pad thickness & scored rotors |
| **Under-Car Fluid Leak** | Fluid color & texture? Location (front center, left/right wheel, rear)? | Clear water = normal A/C condensation; brown/black = engine oil; pink/red = ATF or power steering; green/orange/pink sweet smell = coolant; clear/amber slick = brake fluid | Place clean cardboard overnight under parked car to confirm color & drip spot |
| **Vibration / Noise Driving** | Speed-dependent (e.g., 55–70 mph) vs. RPM-dependent? Changes when turning left vs. right? | Tire imbalance, cupped tire, bent rim, failing wheel bearing (hums louder turning one way), worn CV axle (clicks on tight turns), worn motor mount | Check tire pressure and look for uneven tread wear or sidewall bulges |
| **A/C Blows Warm** | Warm all the time or only at idle? Compressor clutch engaging? Blower fan strong? | Refrigerant leak / low charge, failing A/C compressor, bad condenser fan, blend door actuator | Listen for compressor click when toggling A/C on; check cabin air filter if airflow is weak |
| **Overheating / Cooling** | Overheats at idle/traffic or at highway speed? Heater blows cold? Visible coolant loss? | Low coolant / leak (radiator, hose, water pump), stuck thermostat, failed cooling fan | Check coolant reservoir level **only when engine is completely cold** |

---

## 5. Translating Diagnosis into an Apples-to-Apples Shop Scope

Because an unverified symptom could have 2–3 root causes, avoid asking shops to blindly replace an unconfirmed part unless the user is certain:

1. **Standardized Diagnostic Scope**: Ask each shop for:
   - Their **1-hour diagnostic/inspection fee**
   - Whether the diagnostic fee is **waived or credited toward the repair** if the user proceeds
   - A **ballpark estimate for the most likely repair** (e.g., *"If confirmed to be the alternator, what is your itemized estimate for alternator replacement including parts, labor, shop supplies, and fees?"*)
2. **Record the diagnosis in the session** (`--mode diagnostic`, `--symptoms`, `--obd-codes`, `--likely-causes`, `--safety-flags`) so the baseline estimator and RFQ drafts automatically include diagnostic fee policy questions.
