# PS-081 — Rooftop Solar Net-Metering and Subsidy Settlement Engine
## Revised Architecture & Software Design Specification — v3.0

**Project:** PS-081 – Rooftop Solar Net-Metering and Subsidy Settlement Engine  
**Team ID:** T044 | **Language:** Python 3.10+ | **Domain:** Energy — Rooftop Solar  
**Document Version:** 3.0 (Comprehensive Architecture & Design Specification)  
**Status:** AWAITING TEAM APPROVAL — Architectural Phase Only (Zero Implementation Files / No Application Code)  

---

## Document Classification Legend

To maintain strict architectural rigor, every specification requirement, architectural element, and engineering design choice in this document is labeled using one of three explicit classification tags:

> [!IMPORTANT]
> **Classification Tags Applied Across All Sections**
>
> | Tag | Classification | Operational Meaning |
> | :--- | :--- | :--- |
> | ✅ | **CONFIRMED** | Stated directly, unambiguously, or verbatim in the PS-081 problem statement. |
> | 🔧 | **PROPOSED** | An engineering decision formulated by the architect to make the software modular, maintainable, and viva-ready. Subject to team review and adjustable prior to implementation. |
> | ❓ | **UNRESOLVED** | A domain ambiguity, policy gap, or unstated business convention in the problem statement that requires explicit college mentor / project guide clarification before implementation. Formally logged in [§8. Ambiguity Register](#8-unresolved-ambiguities-for-mentor-clarification). |

---

## Table of Contents

1. [Domain Glossary](#1-domain-glossary)
2. [Business Rule Register (BR-01 to BR-11)](#2-business-rule-register-br-01-to-br-11)
3. [Validation Rules (Mandatory vs Optional)](#3-validation-rules)
4. [Architecture & Class Diagram](#4-architecture--class-diagram)
5. [State Lifecycle Diagrams](#5-state-lifecycle-diagrams)
6. [Traceability Matrix (BRs, Edge Cases & Test Suite)](#6-traceability-matrix)
7. [Key Implementation Decisions (Proposed)](#7-key-implementation-decisions-proposed)
8. [Unresolved Ambiguities for Mentor Clarification](#8-unresolved-ambiguities-for-mentor-clarification)

---

## 1. Domain Glossary

The glossary defines domain terms in plain English for capstone presentation and viva examinations:

| Term ID | Domain Concept | Plain-English Viva Explanation | System Context & Rule Mapping | Classification |
| :--- | :--- | :--- | :--- | :--- |
| **G-01** | **DISCOM** | Distribution Company — the regulated utility enterprise supplying grid electricity. | Regulating body issuing net-metering bills and settling banking credits. | ✅ CONFIRMED |
| **G-02** | **Sanctioned Load (kW)** | Maximum grid electrical load legally authorized for a consumer’s premises. | Sets baseline monthly fixed charges (**BR-04**) and forfeiture threshold (**BR-05**). | ✅ CONFIRMED |
| **G-03** | **Solar PV Capacity (kWp)** | Peak electrical rating of installed rooftop solar panels under standard test conditions. | Used in fixed charge scaling (**BR-04**), export capping (**BR-05**), subsidy tiers (**BR-08**), and export plausibility (**BR-10**). | ✅ CONFIRMED |
| **G-04** | **Bidirectional (Net) Meter** | An electricity meter recording power imported from and exported to the grid. | Input source for monthly meter reading tuples `(import_kwh, export_kwh)`. | ✅ CONFIRMED |
| **G-05** | **Import ($E_{imp}$)** | Grid electricity drawn and consumed by the premises (in kWh). | Ingested monthly; baseline consumption for net-unit calculation (**BR-01**). | ✅ CONFIRMED |
| **G-06** | **Export ($E_{exp}$)** | Excess solar electricity pushed back into the utility grid (in kWh). | Evaluated against plausibility ceiling (**BR-10**) and forfeiture limits (**BR-05**). | ✅ CONFIRMED |
| **G-07** | **Net Units ($E_{net}$)** | Difference between monthly import and export: $E_{imp} - E_{exp}$. | Positive $\rightarrow$ consumption surplus to bill; Negative $\rightarrow$ solar surplus to bank; Zero $\rightarrow$ fixed charge only (**EC-1**). | ✅ CONFIRMED |
| **G-08** | **Banked Energy ($B_{bank}$)** | Running accumulation of unbilled surplus solar units (in kWh) within a settlement cycle. | Carries forward month-to-month (**BR-01**); consumed before slab billing (**BR-03**); settled in March (**BR-06**). | ✅ CONFIRMED |
| **G-09** | **Carry-Forward** | Preserving accumulated green energy units across successive months within a financial year. | Prevents loss of unconsumed seasonal solar surplus during high-generation months. | ✅ CONFIRMED |
| **G-10** | **Settlement Year** | The operational financial cycle spanning **April 1 through March 31**. | Banking accumulates across months and liquidates/resets at the March/April boundary (**BR-06**). | ✅ CONFIRMED |
| **G-11** | **Feed-in Tariff (FiT)** | The unit rate paid by the DISCOM for excess green energy at annual true-up. | Fixed at ₹3.00/kWh under **BR-06**. | ✅ CONFIRMED |
| **G-12** | **Slab Tariff** | Tiered price structure charging higher unit rates as consumption increases. | Applied exclusively to domestic net billed units after bank drawdown (**BR-02**). | ✅ CONFIRMED |
| **G-13** | **Fixed Charges** | Standing monthly capacity charge based on connected power, independent of units used. | Computed per kW based on $\max(\text{Sanctioned Load}, \text{Solar Capacity})$ (**BR-04**). | ✅ CONFIRMED |
| **G-14** | **Electricity Duty** | State tax levied as a percentage of pure energy charges. | 9% for domestic, 6% for commercial; fixed charges are completely exempt (**BR-07**). | ✅ CONFIRMED |
| **G-15** | **Capacity Utilization Factor (CUF)** | Ratio of actual energy output over time relative to running 24/7 at maximum rated capacity. | Used as a 25% upper threshold ($\text{kWp} \times 24 \times \text{Days} \times 0.25$) to flag corrupted/fraudulent readings (**BR-10**). | ✅ CONFIRMED |
| **G-16** | **Credit Note** | Non-cash monetary ledger credit issued for banked units settled at ₹3.00/kWh in March. | Offsets future electricity bills; never cashable (**BR-06**); prohibited from offsetting late interest (**BR-11**). | ✅ CONFIRMED |
| **G-17** | **Export Forfeiture** | Non-compensable discarding of export generation exceeding 100% of monthly import when solar capacity exceeds load. | Anti-speculation penalty under **BR-05** labeled and printed as `FORFEITED`. | ✅ CONFIRMED |
| **G-18** | **Late Payment Interest** | Simple interest penalty levied on delinquent energy and fixed charges past the 15-day grace window. | Accrues at 1.5% per month, prorated daily (**BR-11**). Duty is excluded from the interest base. | ✅ CONFIRMED |
| **G-19** | **Subsidy Tranche** | A single disbursement of capital subsidy released directly to the consumer. | Released exactly 30 days following an inspection `PASS` (**BR-09**). | ✅ CONFIRMED |
| **G-20** | **Commissioning Date** | Official date a rooftop solar installation is verified and connected to the grid. | Determines subsidy scheme applicability (**BR-08**, **EC-5**) and starts the 90-day inspection clock (**BR-09**). | ✅ CONFIRMED |

---

## 2. Business Rule Register (BR-01 to BR-11)

### BR-01: Net Energy Calculation & Monthly Banking
* **Classification:** ✅ CONFIRMED
* **Spec Text:** *"Net units = import - export. Positive net is billed; negative net is banked. Banking carries forward month to month within April–March settlement year."*
* **Inputs:** `import_kwh` ($\ge 0$), `export_kwh` ($\ge 0$), `current_bank` ($\ge 0$).
* **Processing Logic:**
  1. Calculate net energy:
     $$E_{net} = E_{import} - E_{export}$$
  2. If $E_{net} > 0$: Consumption-surplus month. Positive net flows to bank drawdown (**BR-03**) and billing (**BR-02**). Zero units added to bank.
  3. If $E_{net} < 0$: Solar-surplus month. Surplus units $|E_{net}|$ are added to banked energy (subject to **BR-05** forfeiture filtering). Billed energy units = 0.
  4. If $E_{net} = 0$: Net energy is zero. Billed energy units = 0; banked units added = 0 (**EC-1**).
  5. Units in bank roll forward from month to month within the April–March settlement year.
* **Outputs:** `net_units` (Decimal), `units_to_bank` (Decimal), `updated_bank` (Decimal).
* **Invariants:** Raw meter values must be non-negative real numbers; bank accumulation cannot be negative.

---

### BR-02: Slab Tariff & Commercial Tariff
* **Classification:**
  * ✅ CONFIRMED: Slab boundaries (0-100, 101-200, 201-300, >300), slab rates (₹4.00, ₹5.50, ₹7.00, ₹8.00), Commercial flat rate (₹9.00/kWh), and the rule that slabs apply to net billed units, not gross import.
  * 🔧 PROPOSED: Progressive marginal (telescopic) calculation.
  * ❓ UNRESOLVED: Confirmation whether domestic billing is strictly telescopic or non-telescopic (flat slab based on total volume) — see [Ambiguity A-02](#8-unresolved-ambiguities-for-mentor-clarification).
* **Spec Text:** *"Domestic slab tariff: 0–100 kWh: ₹4.00, 101–200 kWh: ₹5.50, 201–300 kWh: ₹7.00, Above 300 kWh: ₹8.00. Commercial tariff: flat ₹9.00/kWh. Slabs apply to net billed units, not gross import."*
* **Inputs:** `category` (`DOMESTIC` | `COMMERCIAL`), `net_billed_units` (Decimal, output of **BR-03**).
* **Processing Logic:**
  * **Commercial Category:** Flat rate of ₹9.00 per kWh across all `net_billed_units`:
    $$\text{Energy Charge} = \text{net\_billed\_units} \times 9.00$$
  * **Domestic Category (Proposed Telescopic / Progressive Marginal Slabs):**
    Each consumption tier is billed only for the units falling within that specific slice:
    * Slab 1 (0 to 100 kWh): ₹4.00 / kWh
    * Slab 2 (101 to 200 kWh): ₹5.50 / kWh
    * Slab 3 (201 to 300 kWh): ₹7.00 / kWh
    * Slab 4 (> 300 kWh): ₹8.00 / kWh
  * *Alternative Non-Telescopic Interpretation (Documented under Ambiguity A-02):*
    If total `net_billed_units` falls into a tier, all units are billed at that tier's single rate (e.g. 150 units $\times$ ₹5.50 = ₹825.00 vs Telescopic ₹675.00). The engine proposes telescopic billing as default while awaiting mentor guidance.
* **Outputs:** `energy_charges` (Decimal).
* **Invariants:** If `net_billed_units == 0`, `energy_charges = 0.00`. Slabs apply exclusively to net billed units post-drawdown.

---

### BR-03: Bank Drawdown Precedence
* **Classification:** ✅ CONFIRMED
* **Spec Text:** *"In positive-net months, banked units are consumed first to reduce billed units. Bank drawdown occurs before slab calculation and is capped at the month's positive net units."*
* **Inputs:** `net_units` ($> 0$), `available_bank` ($\ge 0$).
* **Processing Logic:**
  1. Triggered only when $E_{net} > 0$. If $E_{net} \le 0$, bank drawdown is zero.
  2. Compute drawdown:
     $$\text{bank\_drawdown} = \min(\text{available\_bank}, E_{net})$$
  3. Compute residual net units for billing:
     $$\text{net\_billed\_units} = E_{net} - \text{bank\_drawdown}$$
  4. Compute remaining bank balance:
     $$\text{remaining\_bank} = \text{available\_bank} - \text{bank\_drawdown}$$
* **Outputs:** `bank_drawdown` (Decimal), `net_billed_units` (Decimal), `remaining_bank` (Decimal).
* **Invariants:** $\text{bank\_drawdown} \le E_{net}$; $\text{bank\_drawdown} \le \text{available\_bank}$; $\text{remaining\_bank} \ge 0$.

---

### BR-04: Capacity-Scaled Fixed Charges
* **Classification:** ✅ CONFIRMED
* **Spec Text:** *"Fixed charges: Domestic: ₹50 per kW of sanctioned load per month. Commercial: ₹150 per kW per month. If solar capacity exceeds sanctioned load, use solar capacity for fixed-charge calculation."*
* **Inputs:** `category` (`DOMESTIC` | `COMMERCIAL`), `sanctioned_load_kw` (Decimal), `solar_capacity_kwp` (Decimal).
* **Processing Logic:**
  1. Determine effective billing capacity:
     $$C_{billing} = \max(\text{sanctioned\_load\_kw}, \text{solar\_capacity\_kwp})$$
  2. Apply statutory monthly capacity rates:
     * Domestic: ₹50.00 per kW per month
     * Commercial: ₹150.00 per kW per month
  3. Compute charge:
     $$\text{fixed\_charges} = C_{billing} \times \text{rate\_per\_kw}$$
* **Outputs:** `fixed_charges` (Decimal).
* **Invariants:** Fixed charges are payable every month regardless of whether net billed energy is positive, zero, or negative.

---

### BR-05: Oversized Solar Export Forfeiture
* **Classification:** ✅ CONFIRMED (with literal consequence documented and logged as Ambiguity A-01)
* **Spec Text:** *"If solar capacity exceeds 100% of sanctioned load, exports exceeding 100% of import in any month are not banked. They are forfeited and printed as FORFEITED. Remaining eligible exports are banked normally."*
* **Inputs:** `solar_capacity_kwp`, `sanctioned_load_kw`, `import_kwh`, `export_kwh`.
* **Processing Logic:**
  1. Check condition: Does $\text{solar\_capacity\_kwp} > \text{sanctioned\_load\_kw}$?
     * If False: Rule BR-05 is inactive. 100% of export is eligible for normal net calculation and banking under BR-01.
     * If True: Anti-speculation forfeiture activates.
  2. Forfeiture computation:
     * Eligible export capped at monthly import:
       $$\text{eligible\_export} = \min(\text{export\_kwh}, \text{import\_kwh})$$
     * Forfeited export units:
       $$\text{forfeited\_units} = \max(0.0, \text{export\_kwh} - \text{import\_kwh})$$
     * Print standard audit output: `FORFEITED: <forfeited_units> kWh`
  3. Net units for month evaluated with eligible export:
     $$E_{net} = \text{import\_kwh} - \text{eligible\_export}$$
* **Outputs:** `eligible_export` (Decimal), `forfeited_units` (Decimal), `net_units` (Decimal).

> [!WARNING]
> **Documented Consequence of Literal Wording:**
> Under the verbatim text, when $\text{solar\_capacity} > \text{sanctioned\_load}$, $\text{eligible\_export} = \min(\text{export}, \text{import})$. Thus $E_{net} = \text{import} - \min(\text{export}, \text{import}) \ge 0$. An oversized plant can **never yield negative net units** under this literal rule, and consequently **can never bank surplus energy**. We implement the rule verbatim and maintain this in [Ambiguity A-01](#8-unresolved-ambiguities-for-mentor-clarification) for mentor confirmation.

---

### BR-06: Annual True-Up Settlement & Credit Note
* **Classification:**
  * ✅ CONFIRMED: March settlement trigger, ₹3.00/kWh rate, non-cash credit note, April 1 bank reset, zero bank yields no credit note (**EC-7**).
  * ❓ UNRESOLVED: Scope of credit note offset against future bill components (fixed charges vs duty vs energy only) — see [Ambiguity A-06](#8-unresolved-ambiguities-for-mentor-clarification).
* **Spec Text:** *"In March, remaining banked units are settled at ₹3.00/kWh as a credit note adjustable against future bills only, never cash. Bank resets to zero on 1 April."*
* **Inputs:** `billing_month` (1 to 12), `closing_bank_units` (Decimal).
* **Processing Logic:**
  1. Execution occurs exclusively during the **March** billing run.
  2. Bank check:
     * If $\text{closing\_bank\_units} > 0$:
       $$\text{credit\_note\_amount} = \text{closing\_bank\_units} \times ₹3.00$$
       Generate and print an official Credit Note containing unique ID, consumer ID, settled units, and total credit value.
       Credit value is credited to the consumer's `credit_note_balance`.
     * If $\text{closing\_bank\_units} == 0$:
       No credit note is printed or generated (**EC-7**).
  3. Settlement sequencing: March bill processing runs to completion first; on **1 April**, the energy bank resets to zero:
     $$\text{bank\_units} = 0.00$$
* **Outputs:** `credit_note` (CreditNote object or None), `bank_reset_flag` (bool).
* **Invariants:** Credit notes are non-refundable in cash. Credit notes cannot offset late payment interest (**BR-11**).

---

### BR-07: Statutory Electricity Duty & Minimum Billing
* **Classification:** ✅ CONFIRMED
* **Spec Text:** *"Electricity duty: Domestic: 9% of energy charges. Commercial: 6% of energy charges. Duty applies only to energy charges, not fixed charges. Minimum bill = fixed charge plus duty on zero energy."*
* **Inputs:** `category` (`DOMESTIC` | `COMMERCIAL`), `energy_charges` (Decimal, output of **BR-02**).
* **Processing Logic:**
  1. Duty rate mapping:
     * Domestic: 9% (0.09) of energy charges
     * Commercial: 6% (0.06) of energy charges
  2. Duty computation:
     $$\text{duty} = \text{energy\_charges} \times \text{duty\_rate}$$
  3. Fixed charges are legally excluded from the duty assessment base.
  4. Minimum bill rule: If `energy_charges == 0.00`, $\text{duty} = ₹0.00$.
     $$\text{minimum\_monthly\_bill} = \text{fixed\_charges} + ₹0.00 = \text{fixed\_charges}$$
* **Outputs:** `electricity_duty` (Decimal).
* **Invariants:** Electricity duty cannot be negative; duty is computed on energy charges prior to any credit note adjustments.

---

### BR-08: Central Government Subsidy Calculation
* **Classification:** ✅ CONFIRMED (Reconciled with EC-5 and V-M4)
* **Spec Text:** *"Domestic installations commissioned on or after 1 April are eligible for subsidy: ₹30,000/kW for first 2 kW. ₹18,000/kW for third kW. Maximum subsidy ₹78,000 for 3 kW and above. Commercial installations receive no subsidy."*
* **Inputs:** `category` (`DOMESTIC` | `COMMERCIAL`), `solar_capacity_kwp` (Decimal), `commissioning_date` (date).
* **Processing Logic:**
  1. **Category Filter:** If `category == COMMERCIAL`, $\text{subsidy} = ₹0.00$ (`NOT_ELIGIBLE`).
  2. **Commissioning Date Evaluation:**
     * If `category == DOMESTIC` and `commissioning_date` is on or after 1 April of the active scheme year: Eligible under current scheme rates.
     * If `category == DOMESTIC` and `commissioning_date` is on or before 31 March (e.g. 31 March per **EC-5**): The application status is flagged as `PREVIOUS_YEAR_SCHEME_APPLIES`. No current-scheme subsidy is calculated pending rate confirmation.
  3. **Current Scheme Domestic Capacity Tiers (Continuous Pro-rata):**
     * First 2 kW ($0 < C \le 2.0$ kW): ₹30,000 per kW.
     * Third kW ($2.0 < C \le 3.0$ kW): ₹18,000 per kW.
     * Capacity $> 3.0$ kW: Hard ceiling capped at ₹78,000.
  4. **Mathematical Formula:**
     * For $C \le 2.0$: $\text{subsidy} = C \times 30000$
     * For $2.0 < C \le 3.0$: $\text{subsidy} = (2.0 \times 30000) + ((C - 2.0) \times 18000) = 60000 + (C - 2.0) \times 18000$
     * For $C > 3.0$: $\text{subsidy} = ₹78,000.00$
* **Outputs:** `subsidy_amount` (Decimal) OR status code `PREVIOUS_YEAR_SCHEME_APPLIES`.
* **Worked Example (EC-3):** Domestic 2.5 kWp $\rightarrow 60,000 + (0.5 \times 18,000) = ₹69,000.00$.

---

### BR-09: Subsidy Inspection, Lapse & Disbursement Schedule
* **Classification:**
  * ✅ CONFIRMED: 90-day inspection window (day 90 valid, day 91 lapses), 10% penalty upon re-filing, single tranche disbursement exactly 30 days post-PASS.
  * ❓ UNRESOLVED: Procedural handling of an inspection `FAIL` — see [Ambiguity A-05](#8-unresolved-ambiguities-for-mentor-clarification).
* **Spec Text:** *"Subsidy is released in one tranche 30 days after inspection PASS. Inspection must occur within 90 days of commissioning. Otherwise application lapses and must be re-filed. Re-filing reduces subsidy by 10%."*
* **Inputs:** `commissioning_date`, `inspection_date`, `inspection_result` (`PASS` | `FAIL`), `is_refiled` (bool).
* **Processing Logic:**
  1. Determine inspection latency:
     $$\Delta_{\text{days}} = \text{inspection\_date} - \text{commissioning\_date}$$
  2. Inspection Window Gate:
     * If $\Delta_{\text{days}} \le 90$: Inspection is within legal statutory window (**EC-4**: Day 90 is allowed).
     * If $\Delta_{\text{days}} > 90$: Application **LAPSES** (**EC-4**: Day 91 causes lapse). Status $\rightarrow$ `LAPSED`. Must be re-filed.
  3. Re-filing Penalty:
     * When re-filed, status transitions to `REFILED`.
     * The payable subsidy is permanently discounted by 10%:
       $$\text{payable\_subsidy} = \text{calculated\_subsidy} \times 0.90$$
  4. Inspection Outcome:
     * If `inspection_result == PASS`:
       $$\text{disbursement\_date} = \text{inspection\_date} + 30\text{ days}$$
       Released in exactly one tranche on `disbursement_date`. Status $\rightarrow$ `DISBURSED`.
     * If `inspection_result == FAIL`:
       Status $\rightarrow$ `INSPECTION_FAILED`. (No automatic re-inspection assumed; flagged under Ambiguity A-05).
* **Outputs:** `subsidy_status` (SubsidyStatus), `disbursement_date` (date or None), `final_subsidy_amount` (Decimal).

---

### BR-10: Meter Export Plausibility Validation
* **Classification:**
  * ✅ CONFIRMED: Export ceiling formula ($\text{kWp} \times 24 \times \text{Days} \times 0.25$), rejection trigger, imputation via average of last 3 accepted months.
  * 🔧 PROPOSED: Imputation applied exclusively to export reading (import reading used as reported).
  * ❓ UNRESOLVED: Imputation fallback when $<3$ accepted months exist ([Ambiguity A-04](#8-unresolved-ambiguities-for-mentor-clarification)) and whether import should also be estimated ([Ambiguity A-03](#8-unresolved-ambiguities-for-mentor-clarification)).
* **Spec Text:** *"Meter export validation: Maximum plausible export = capacity kWp × 24 × number of days × 0.25. If exceeded, reading is REJECTED and the month is estimated using the average of the last 3 accepted months."*
* **Inputs:** `solar_capacity_kwp`, `days_in_month`, `reported_export_kwh`, `historical_accepted_readings`.
* **Processing Logic:**
  1. Calculate maximum theoretical export ceiling (25% CUF upper limit):
     $$\text{max\_plausible\_export} = \text{solar\_capacity\_kwp} \times 24 \times \text{days\_in\_month} \times 0.25$$
  2. Validation Check:
     * If $\text{reported\_export\_kwh} \le \text{max\_plausible\_export}$: Status $\rightarrow$ `ACCEPTED`.
     * If $\text{reported\_export\_kwh} > \text{max\_plausible\_export}$: Status $\rightarrow$ `REJECTED`.
  3. Imputation (when $\ge 3$ accepted historical months exist):
     $$\text{effective\_export\_kwh} = \frac{\sum_{i=1}^{3} \text{accepted\_export}_i}{3}$$
     `is_estimated = True`.
  4. Calendar Days Handling:
     * Non-leap February: 28 days ($\text{Max} = \text{kWp} \times 24 \times 28 \times 0.25$) — **EC-6**.
     * Leap year February: 29 days ($\text{Max} = \text{kWp} \times 24 \times 29 \times 0.25$).
* **Outputs:** `export_status` (`ACCEPTED` | `REJECTED`), `effective_export_kwh` (Decimal), `is_estimated` (bool).

---

### BR-11: Late Payment Interest & Credit Note Non-Offset
* **Classification:**
  * ✅ CONFIRMED: 15-day grace window, simple interest on energy + fixed charges, daily prorating, credit notes strictly prohibited from offsetting late interest.
  * 🔧 PROPOSED: 30-day commercial month convention ($0.015 / 30$).
  * ❓ UNRESOLVED: Day-count convention confirmation ([Ambiguity A-07](#8-unresolved-ambiguities-for-mentor-clarification)) and credit note offset scope against remaining bill components ([Ambiguity A-06](#8-unresolved-ambiguities-for-mentor-clarification)).
* **Spec Text:** *"Bills unpaid 15 days after bill date accrue 1.5% per month simple interest on energy charges and fixed charges, prorated by days. Credit notes cannot offset late-payment interest."*
* **Inputs:** `bill_date`, `payment_date`, `energy_charges`, `fixed_charges`.
* **Processing Logic:**
  1. Determine grace due date:
     $$\text{due\_date} = \text{bill\_date} + 15\text{ days}$$
  2. Grace Period Check:
     * If $\text{payment\_date} \le \text{due\_date}$: $\text{late\_interest} = ₹0.00$.
     * If $\text{payment\_date} > \text{due\_date}$:
       $$\text{overdue\_days} = (\text{payment\_date} - \text{due\_date}).\text{days}$$
  3. Interest Base Assessment:
     $$\text{interest\_base} = \text{energy\_charges} + \text{fixed\_charges}$$
     *(Note: Electricity duty is excluded per confirmed spec text).*
  4. Interest Calculation (Proposed 30-day Month Divisor):
     $$\text{late\_interest} = \text{interest\_base} \times \left(\frac{0.015}{30}\right) \times \text{overdue\_days}$$
  5. Credit Note Enforcement:
     Credit note balances cannot offset `late_interest`. Late interest must be satisfied via direct cash/payment settlement.
* **Outputs:** `late_interest` (Decimal).

---

## 3. Validation Rules

Validation checks are divided into mandatory specification constraints and optional architectural guardrails:

### 3.1 Mandatory Validations (✅ CONFIRMED)

| Validation ID | Domain Rule Description | Specification Anchor | Enforcement Action |
| :--- | :--- | :--- | :--- |
| **V-M1** | Export plausibility ceiling: $\text{export} \le \text{kWp} \times 24 \times \text{Days} \times 0.25$ | BR-10, EC-6 | Flag reading as `REJECTED`; trigger 3-month historical imputation. |
| **V-M2** | Inspection window limit: $\Delta_{\text{days}} \le 90$ days | BR-09, EC-4 | Day 90 passes; Day 91 transitions status to `LAPSED` (requires re-filing with 10% penalty). |
| **V-M3** | Commercial subsidy ban: Commercial installations receive zero subsidy | BR-08 | Return subsidy = ₹0.00; status `NOT_ELIGIBLE`. |
| **V-M4** | Scheme date gate: Commissioning $\ge$ 1 April is eligible under current scheme; prior dates trigger previous year's scheme | BR-08, EC-5 | Commissioning on or after 1 April qualifies for current subsidy calculation; commissioning on or before 31 March returns status `PREVIOUS_YEAR_SCHEME_APPLIES` (do not treat as ineligible, do not compute under current rates; await confirmed rate table). |
| **V-M5** | Subsidy maximum ceiling: Domestic subsidy cannot exceed ₹78,000 | BR-08 | Clamp domestic subsidy to ₹78,000.00. |
| **V-M6** | Feed-in Tariff rate invariance: Annual settlement banked unit rate is fixed at ₹3.00/kWh | BR-06 | True-up rate is immutable at ₹3.00/kWh. |

### 3.2 Optional / Proposed Defensive Validations (🔧 PROPOSED)

These defensive checks represent standard engineering practice for utility systems. They are isolated in a separate validation module and can be enabled or disabled without modifying the business core:

| Validation ID | Guardrail Check | Architectural Justification | Default Action |
| :--- | :--- | :--- | :--- |
| **V-O1** | Non-negative readings: $\text{import} \ge 0$, $\text{export} \ge 0$ | Physical utility meters cannot record negative cumulative units. | Reject record with input parse error. |
| **V-O2** | Non-zero capacities: $\text{sanctioned\_load} > 0$, $\text{solar\_capacity} > 0$ | Grid connection cannot have zero electrical capacity. | Reject registration record. |
| **V-O3** | Chronological integrity: $\text{commissioning\_date} \le \text{inspection\_date} \le \text{billing\_date}$ | Prevents anachronistic lifecycle events. | Reject event sequence with date order error. |
| **V-O4** | Numeric boundary parse: import/export values are valid Decimals | Prevents corrupted string or NaN ingestion from CSV. | Abort file ingest with syntax error report. |

---

## 4. Architecture & Class Diagram

The proposed architecture adopts a decoupled, pure Python 3.10 standard library design. Data models are immutable `@dataclass` structures; computing engines are stateless service classes.

> [!NOTE]
> **Cardinality & Pluggability Notes:**
> - `Consumer` to `SolarInstallation` is modeled with a `🔧 PROPOSED` 1-to-1 relationship for project simplicity, while formally logging whether 1-to-N is required under [Ambiguity A-08](#8-unresolved-ambiguities-for-mentor-clarification).
> - `CreditNoteLedger` maintains balances independently. Bill component offsetting is cleanly separated from balance tracking, awaiting resolution of [Ambiguity A-06](#8-unresolved-ambiguities-for-mentor-clarification).

```mermaid
classDiagram
    direction TB

    class Category {
        <<enumeration>>
        DOMESTIC
        COMMERCIAL
    }

    class ReadingStatus {
        <<enumeration>>
        ACCEPTED
        REJECTED
    }

    class SubsidyStatus {
        <<enumeration>>
        NOT_ELIGIBLE
        PREVIOUS_YEAR_SCHEME_APPLIES
        PENDING_INSPECTION
        INSPECTION_PASSED
        INSPECTION_FAILED
        LAPSED
        REFILED
        DISBURSED
    }

    class Consumer {
        +str consumer_id
        +str name
        +Category category
        +Decimal sanctioned_load_kw
        +date connection_date
        +Decimal credit_note_balance
        +Decimal banked_energy_units
    }

    class SolarInstallation {
        +str plant_id
        +str consumer_id
        +Decimal capacity_kwp
        +date commissioning_date
        +bool subsidy_eligible
        +SubsidyStatus subsidy_status
    }

    class MeterReading {
        +str reading_id
        +str consumer_id
        +int year
        +int month
        +int days_in_month
        +Decimal raw_import_kwh
        +Decimal raw_export_kwh
        +Decimal effective_export_kwh
        +ReadingStatus export_status
        +bool is_estimated
        +Decimal forfeited_export_kwh
    }

    class Bill {
        +str bill_id
        +str consumer_id
        +date bill_date
        +int billing_year
        +int billing_month
        +Decimal import_kwh
        +Decimal export_kwh
        +Decimal net_units
        +Decimal bank_drawdown_units
        +Decimal net_billed_units
        +Decimal opening_bank
        +Decimal closing_bank
        +Decimal energy_charges
        +Decimal fixed_charges
        +Decimal electricity_duty
        +Decimal gross_amount
        +Decimal credit_applied
        +Decimal late_interest
        +Decimal net_payable
        +Decimal forfeited_units
    }

    class CreditNote {
        +str credit_note_id
        +str consumer_id
        +date issue_date
        +Decimal settled_units
        +Decimal rate_per_unit
        +Decimal total_credit_amount
    }

    class SubsidyApplication {
        +str application_id
        +str consumer_id
        +SubsidyStatus status
        +Decimal calculated_subsidy
        +Decimal final_subsidy
        +date inspection_date
        +str inspection_result
        +bool is_refiled
        +date disbursement_date
    }

    class ConsumerLedgerEntry {
        +str consumer_id
        +int year
        +int month
        +Decimal imported_units
        +Decimal exported_units
        +Decimal banked_units_opening
        +Decimal banked_units_closing
        +Decimal billed_units
        +Decimal billed_amount
        +Decimal credit_note_balance
    }

    class MeterValidationEngine {
        +compute_max_plausible_export(capacity_kwp, days) Decimal
        +validate_export(reading, installation, history) MeterReading
    }

    class NetMeteringEngine {
        +compute_net_units(import_kwh, export_kwh) Decimal
        +apply_forfeiture(installation, consumer, import_kwh, export_kwh) tuple
        +drawdown_bank(net_units, available_bank) tuple
    }

    class TariffEngine {
        +calculate_energy_charges(category, net_billed_units) Decimal
        +calculate_fixed_charges(category, sanctioned_load, solar_capacity) Decimal
        +calculate_electricity_duty(category, energy_charges) Decimal
    }

    class AnnualSettlementEngine {
        +settle_banked_units(closing_bank) CreditNote or None
        +reset_bank_on_april_first() Decimal
    }

    class SubsidyEngine {
        +evaluate_subsidy(category, capacity_kwp, commissioning_date) tuple
        +verify_inspection_window(commissioning_date, inspection_date) bool
        +apply_refile_penalty(base_subsidy) Decimal
        +compute_disbursement_date(inspection_date) date
    }

    class LatePaymentEngine {
        +calculate_interest(bill_date, payment_date, energy_charges, fixed_charges) Decimal
    }

    class BillingOrchestrator {
        +process_monthly_bill(consumer, installation, reading) Bill
        +process_march_trueup(consumer) CreditNote or None
        +apply_credit_note_balance(bill, credit_balance) tuple
        +build_ledger_entry(consumer, bill) ConsumerLedgerEntry
    }

    Consumer "1" -- "1" SolarInstallation : owns (Proposed 1:1 assumption)
    Consumer "1" -- "*" MeterReading : submits
    Consumer "1" -- "*" Bill : receives
    Consumer "1" -- "*" CreditNote : holds
    Consumer "1" -- "*" ConsumerLedgerEntry : ledger
    Consumer "1" -- "0..1" SubsidyApplication : applies

    BillingOrchestrator ..> MeterValidationEngine : validates readings
    BillingOrchestrator ..> NetMeteringEngine : computes net and banking
    BillingOrchestrator ..> TariffEngine : computes charges and duty
    BillingOrchestrator ..> AnnualSettlementEngine : executes March settlement
    BillingOrchestrator ..> LatePaymentEngine : computes overdue interest
    SubsidyEngine ..> SubsidyApplication : updates state
```

---

## 5. State Lifecycle Diagrams

### 5.1 Monthly Billing & Settlement State Lifecycle

```mermaid
stateDiagram-v2
    [*] --> MeterReadingIngested: Monthly Bidirectional Reading Ingested

    MeterReadingIngested --> ExportValidation: Evaluate 25% CUF Plausibility (BR-10)

    state ExportValidation {
        [*] --> CheckCUF
        CheckCUF --> ReadingAccepted: export <= max_plausible_export
        CheckCUF --> ReadingRejected: export > max_plausible_export
        ReadingRejected --> ImputeHistory: Impute via 3-month accepted average
        ImputeHistory --> ReadingAccepted: effective_export assigned
    }

    ReadingAccepted --> ForfeitureCheck: Check System Sizing (BR-05)

    state ForfeitureCheck {
        [*] --> CapacityRatio
        CapacityRatio --> SizingCompliant: Solar <= Sanctioned Load
        CapacityRatio --> OversizedSystem: Solar > Sanctioned Load
        OversizedSystem --> CapExportPortion: eligible_export = min(export, import)
        CapExportPortion --> LogForfeiture: Log "FORFEITED" units
        LogForfeiture --> SizingCompliant
    }

    SizingCompliant --> NetEnergyAccounting: Calculate Net Units (BR-01)

    state NetEnergyAccounting {
        [*] --> NetDifference: Net = Import - Eligible Export
        NetDifference --> ConsumptionSurplus: Net > 0
        NetDifference --> SolarSurplus: Net < 0
        NetDifference --> ExactBalance: Net == 0 (EC-1)

        ConsumptionSurplus --> BankDrawdown: Consume Banked Units First (BR-03)
        BankDrawdown --> SlabTariffCalculation: Apply Tariffs to Residual Units (BR-02)

        SolarSurplus --> AccumulateToBank: Add |Net| to Energy Bank
        AccumulateToBank --> ZeroEnergyCharges: Billed Units = 0

        ExactBalance --> ZeroEnergyCharges: Billed Units = 0
    }

    SlabTariffCalculation --> StatutoryAssessment
    ZeroEnergyCharges --> StatutoryAssessment

    state StatutoryAssessment {
        [*] --> AssessFixedCharges: max(Load, Solar) * Rate (BR-04)
        AssessFixedCharges --> AssessElectricityDuty: Duty % on Energy Charge (BR-07)
        AssessElectricityDuty --> AssembleGrossBill: Gross = Energy + Fixed + Duty
    }

    AssembleGrossBill --> EvaluateMarchCycle: Check Billing Month

    state EvaluateMarchCycle {
        [*] --> CheckMonth
        CheckMonth --> StandardMonth: Month is April through February
        CheckMonth --> MarchTrueUpMonth: Month is March (Month 3)

        state MarchTrueUpMonth {
            [*] --> InspectClosingBank: BR-06
            InspectClosingBank --> IssueCreditNote: Closing Bank > 0 (@ Rs 3/unit)
            InspectClosingBank --> ZeroBankTrueUp: Closing Bank == 0 (EC-7)
            IssueCreditNote --> MarchBillFinalized
            ZeroBankTrueUp --> MarchBillFinalized
        }
    }

    StandardMonth --> BillFinalized
    MarchBillFinalized --> ResetBankAprilFirst: 1 April New Year Transition (BR-06)
    ResetBankAprilFirst --> BillFinalized: Bank Resets to Zero

    BillFinalized --> PaymentCollection: Issue Bill to Consumer

    state PaymentCollection {
        [*] --> DateAudit
        DateAudit --> PaidOnTime: Payment Date <= Bill Date + 15 Days
        DateAudit --> OverduePayment: Payment Date > Bill Date + 15 Days
        OverduePayment --> AccrueLateInterest: Accrue 1.5%/mo Daily Prorated (BR-11)
        AccrueLateInterest --> CollectPayment
        PaidOnTime --> CollectPayment
    }

    CollectPayment --> [*]
```

### 5.2 Subsidy Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Registered: Plant Commissioned & Registered

    Registered --> CategoryFilter: Inspect Consumer Category
    CategoryFilter --> SubsidyDisallowed: Category == COMMERCIAL (BR-08)
    CategoryFilter --> DateFilter: Category == DOMESTIC

    DateFilter --> PriorSchemeHandover: Commissioned <= 31 March (EC-5)
    DateFilter --> ActiveSchemeEligible: Commissioned >= 1 April (BR-08)

    PriorSchemeHandover --> [*]: Flag PREVIOUS_YEAR_SCHEME_APPLIES

    ActiveSchemeEligible --> InspectionScheduled: Application Lodged

    InspectionScheduled --> AuditInspectionWindow: Field Inspection Conducted

    state AuditInspectionWindow {
        [*] --> WindowDelta
        WindowDelta --> ValidWindow: Delta <= 90 Days (EC-4 Day 90 OK)
        WindowDelta --> LapsedWindow: Delta > 90 Days (EC-4 Day 91 Lapses)
    }

    LapsedWindow --> StatusLapsed: BR-09 Application Lapses
    StatusLapsed --> ReFilingWorkflow: Re-file Application
    ReFilingWorkflow --> PenaltyDeduction: Apply 10% Subsidy Reduction (BR-09)
    PenaltyDeduction --> ValidWindow: Re-inspection within valid window

    ValidWindow --> EvaluateInspectionResult

    state EvaluateInspectionResult {
        [*] --> InspectionVerdict
        InspectionVerdict --> InspectionSuccess: Result == PASS
        InspectionSuccess --> EscrowWait30Days: Wait 30 Calendar Days (BR-09)
        InspectionVerdict --> InspectionDefect: Result == FAIL
    }

    EscrowWait30Days --> DisbursedSingleTranche: Funds Released to Consumer
    InspectionDefect --> UnresolvedFailureState: Status INSPECTION_FAILED (Ambiguity A-05)

    SubsidyDisallowed --> [*]: Zero Subsidy (NOT_ELIGIBLE)
    DisbursedSingleTranche --> [*]
    UnresolvedFailureState --> [*]: Requires Mentor Clarification
```

---

## 6. Traceability Matrix

### 6.1 Business Rules to Pytest Unit Tests

| Requirement ID | Summary Requirement | Planned Pytest Module & Test Function | Verification Scenario & Invariants | Clarification Dependency |
| :--- | :--- | :--- | :--- | :--- |
| **BR-01** | Net units = import - export; positive billed, negative banked; carries forward | `test_net_metering.py`<br>`test_br01_positive_net_is_billed()` | Import 250, Export 100 $\rightarrow$ Net 150 (billed); Bank addition = 0. | None (✅ CONFIRMED) |
| **BR-01** | Negative net is added to bank | `test_net_metering.py`<br>`test_br01_negative_net_is_banked()` | Import 100, Export 250 $\rightarrow$ Net -150; Bank addition = 150. | None (✅ CONFIRMED) |
| **BR-01** | Bank carries forward month to month | `test_net_metering.py`<br>`test_br01_bank_carryforward_across_months()` | Bank accumulated in May carries into June unbroken. | None (✅ CONFIRMED) |
| **BR-02 (Dom)** | Domestic slab 0-100 kWh @ ₹4.00 | `test_tariff.py`<br>`test_br02_domestic_slab_boundary_100()` | Exactly 100 kWh billed $\rightarrow 100 \times 4.00 = ₹400.00$. | Depends on Ambiguity A-02 (Telescopic assumption) |
| **BR-02 (Dom)** | Domestic slab 101 boundary | `test_tariff.py`<br>`test_br02_domestic_slab_boundary_101()` | 101 kWh billed $\rightarrow (100 \times 4.00) + (1 \times 5.50) = ₹405.50$. | Depends on Ambiguity A-02 (Telescopic assumption) |
| **BR-02 (Dom)** | Domestic slab 101-200 kWh boundary (200) | `test_tariff.py`<br>`test_br02_domestic_slab_boundary_200()` | 200 kWh billed $\rightarrow (100 \times 4.00) + (100 \times 5.50) = ₹950.00$. | Depends on Ambiguity A-02 (Telescopic assumption) |
| **BR-02 (Dom)** | Domestic slab 201 boundary | `test_tariff.py`<br>`test_br02_domestic_slab_boundary_201()` | 201 kWh billed $\rightarrow ₹950.00 + (1 \times 7.00) = ₹957.00$. | Depends on Ambiguity A-02 (Telescopic assumption) |
| **BR-02 (Dom)** | Domestic slab 201-300 kWh boundary (300) | `test_tariff.py`<br>`test_br02_domestic_slab_boundary_300()` | 300 kWh billed $\rightarrow (100 \times 4) + (100 \times 5.5) + (100 \times 7) = ₹1,650.00$. | Depends on Ambiguity A-02 (Telescopic assumption) |
| **BR-02 (Dom)** | Domestic slab >300 kWh boundary (301) | `test_tariff.py`<br>`test_br02_domestic_slab_boundary_301()` | 301 kWh billed $\rightarrow ₹1,650.00 + (1 \times 8.00) = ₹1,658.00$. | Depends on Ambiguity A-02 (Telescopic assumption) |
| **BR-02 (Dom)** | Domestic slab >300 kWh general case (350) | `test_tariff.py`<br>`test_br02_domestic_slab_350()` | 350 kWh billed $\rightarrow ₹1,650.00 + (50 \times 8.00) = ₹2,050.00$. | Depends on Ambiguity A-02 (Telescopic assumption) |
| **BR-02 (Com)** | Commercial flat tariff @ ₹9.00/kWh | `test_tariff.py`<br>`test_br02_commercial_flat_tariff()` | 250 kWh net billed $\rightarrow 250 \times 9.00 = ₹2,250.00$. | None (✅ CONFIRMED) |
| **BR-02** | Zero billed units results in zero charge | `test_tariff.py`<br>`test_br02_zero_net_billed_zero_energy_charge()` | 0 kWh net billed $\rightarrow$ Energy charge = ₹0.00. | None (✅ CONFIRMED) |
| **BR-03** | Bank drawdown consumed first in positive months | `test_net_metering.py`<br>`test_br03_bank_drawdown_partial()` | Net 120, Bank 50 $\rightarrow$ Drawdown 50, Billed 70, Bank 0. | None (✅ CONFIRMED) |
| **BR-03** | Bank drawdown capped at positive net units | `test_net_metering.py`<br>`test_br03_bank_drawdown_capped_at_net()` | Net 60, Bank 100 $\rightarrow$ Drawdown 60, Billed 0, Bank 40. | None (✅ CONFIRMED) |
| **BR-04** | Domestic fixed charges @ ₹50/kW when load $\ge$ solar | `test_tariff.py`<br>`test_br04_fixed_charges_domestic_load_dominant()` | Load 5kW, Solar 3kW $\rightarrow 5 \times 50 = ₹250.00$. | None (✅ CONFIRMED) |
| **BR-04** | Fixed charges scaled to solar capacity when solar > load | `test_tariff.py`<br>`test_br04_fixed_charges_solar_dominant()` | Load 3kW, Solar 6kW $\rightarrow 6 \times 50 = ₹300.00$. | None (✅ CONFIRMED) |
| **BR-04** | Commercial fixed charges @ ₹150/kW | `test_tariff.py`<br>`test_br04_fixed_charges_commercial()` | Load 4kW, Solar 2kW $\rightarrow 4 \times 150 = ₹600.00$. | None (✅ CONFIRMED) |
| **BR-05** | Oversized solar exports exceeding 100% of import forfeited | `test_net_metering.py`<br>`test_br05_oversized_forfeiture_exceeding_import()` | Solar 5kW > Load 3kW; Import 100, Export 250 $\rightarrow$ Forfeited 150, Eligible 100, Net 0. | Depends on Ambiguity A-01 |
| **BR-05** | No forfeiture when solar $\le$ sanctioned load | `test_net_metering.py`<br>`test_br05_no_forfeiture_when_load_greater()` | Solar 3kW $\le$ Load 5kW; Import 100, Export 250 $\rightarrow$ Forfeited 0, Bank 150. | None (✅ CONFIRMED) |
| **BR-06** | March settlement converts bank to credit note @ ₹3.00/kWh | `test_settlement.py`<br>`test_br06_march_settlement_issues_credit_note()` | March closing bank 200 $\rightarrow$ Credit note issued for ₹600.00. | Depends on Ambiguity A-06 |
| **BR-06** | Bank resets to zero on 1 April following March true-up | `test_settlement.py`<br>`test_br06_april_first_bank_reset()` | Following March settlement, energy bank on 1 April is 0.00. | None (✅ CONFIRMED) |
| **BR-06** | Non-March months do not trigger true-up | `test_settlement.py`<br>`test_br06_non_march_months_no_settlement()` | Bank 200 in November $\rightarrow$ Credit note is None; Bank unchanged. | None (✅ CONFIRMED) |
| **BR-07** | Domestic duty @ 9% on energy charges only | `test_tariff.py`<br>`test_br07_domestic_duty_calculation()` | Energy ₹1,000, Fixed ₹250 $\rightarrow$ Duty $= 1000 \times 0.09 = ₹90.00$. | None (✅ CONFIRMED) |
| **BR-07** | Commercial duty @ 6% on energy charges only | `test_tariff.py`<br>`test_br07_commercial_duty_calculation()` | Energy ₹1,000, Fixed ₹600 $\rightarrow$ Duty $= 1000 \times 0.06 = ₹60.00$. | None (✅ CONFIRMED) |
| **BR-07** | Duty is ₹0 on zero energy charge; minimum bill = fixed charge | `test_tariff.py`<br>`test_br07_duty_on_zero_energy_minimum_bill()` | Energy ₹0.00, Fixed ₹250 $\rightarrow$ Duty ₹0.00, Gross bill ₹250.00. | None (✅ CONFIRMED) |
| **BR-08** | Subsidy for Domestic 1 kW system | `test_subsidy.py`<br>`test_br08_subsidy_1kw_domestic()` | 1 kW Domestic $\rightarrow 1 \times 30,000 = ₹30,000.00$. | None (✅ CONFIRMED) |
| **BR-08** | Subsidy for Domestic 2 kW system | `test_subsidy.py`<br>`test_br08_subsidy_2kw_domestic()` | 2 kW Domestic $\rightarrow 2 \times 30,000 = ₹60,000.00$. | None (✅ CONFIRMED) |
| **BR-08** | Subsidy for Domestic 3 kW system | `test_subsidy.py`<br>`test_br08_subsidy_3kw_domestic()` | 3 kW Domestic $\rightarrow 60,000 + 18,000 = ₹78,000.00$. | None (✅ CONFIRMED) |
| **BR-08** | Subsidy for Domestic >3 kW capped at ₹78,000 | `test_subsidy.py`<br>`test_br08_subsidy_above_3kw_capped()` | 5 kW Domestic $\rightarrow$ Capped at ₹78,000.00. | None (✅ CONFIRMED) |
| **BR-08** | Commercial installations receive ₹0 subsidy | `test_subsidy.py`<br>`test_br08_commercial_subsidy_zero()` | 5 kW Commercial $\rightarrow$ Subsidy = ₹0.00 (`NOT_ELIGIBLE`). | None (✅ CONFIRMED) |
| **BR-09** | Inspection within 90 days PASS triggers disbursement | `test_subsidy.py`<br>`test_br09_inspection_within_window_pass()` | Comm Jan 1, Inspect March 2 (Day 60) PASS $\rightarrow$ Disburse April 1. | None (✅ CONFIRMED) |
| **BR-09** | Inspection on day 91 causes lapse | `test_subsidy.py`<br>`test_br09_inspection_day_91_lapses()` | Comm Jan 1, Inspect April 2 (Day 91) $\rightarrow$ Status `LAPSED`. | None (✅ CONFIRMED) |
| **BR-09** | Re-filing applies 10% penalty to subsidy | `test_subsidy.py`<br>`test_br09_refile_applies_10_percent_penalty()` | Subsidy ₹78,000 re-filed $\rightarrow 78,000 \times 0.90 = ₹70,200.00$. | None (✅ CONFIRMED) |
| **BR-10** | Plausible export within 25% CUF accepted | `test_validation.py`<br>`test_br10_export_within_cuf_accepted()` | 5 kW, 30 days (max 900 kWh), Export 800 $\rightarrow$ `ACCEPTED`. | None (✅ CONFIRMED) |
| **BR-10** | Implausible export > 25% CUF rejected & estimated | `test_validation.py`<br>`test_br10_export_exceeding_cuf_rejected()` | 5 kW, 30 days (max 900 kWh), Export 950 $\rightarrow$ `REJECTED`, estimated via 3-mo avg. | Depends on Ambiguities A-03, A-04 |
| **BR-11** | Payment within 15 days incurs zero interest | `test_late_payment.py`<br>`test_br11_on_time_payment_zero_interest()` | Paid on day 15 following bill date $\rightarrow$ Interest = ₹0.00. | None (✅ CONFIRMED) |
| **BR-11** | Late payment interest accrues 1.5%/mo daily prorated | `test_late_payment.py`<br>`test_br11_overdue_interest_calculation()` | Base ₹1,000, 10 days overdue past grace $\rightarrow 1000 \times (0.015/30) \times 10 = ₹5.00$. | Depends on Ambiguity A-07 |
| **BR-11** | Credit notes cannot offset late-payment interest | `test_late_payment.py`<br>`test_br11_credit_note_cannot_offset_interest()` | Overdue bill with credit note: interest must remain payable in cash/direct funds. | None (✅ CONFIRMED) |

---

### 6.2 Explicit Edge Cases to Pytest Tests

| Edge Case ID | Specification Edge Case Statement | Planned Pytest Module & Test Function | Specific Verification Criteria | Clarification Dependency |
| :--- | :--- | :--- | :--- | :--- |
| **EC-01** | Net exactly zero: bill equals fixed charge plus zero duty | `test_edge_cases.py`<br>`test_ec01_net_exactly_zero()` | Import 150 kWh, Export 150 kWh $\rightarrow$ Net 0; Energy ₹0, Duty ₹0; Total bill = Fixed charge. | None (✅ CONFIRMED) |
| **EC-02** | Banked units exactly equal positive net units: billed energy is zero | `test_edge_cases.py`<br>`test_ec02_banked_equals_positive_net()` | Net 100 kWh, Bank 100 kWh $\rightarrow$ Drawdown 100, Net billed 0, Energy ₹0, Closing Bank 0. | None (✅ CONFIRMED) |
| **EC-03** | 2.5 kW installation: subsidy = $2 \times ₹30,000 + 0.5 \times ₹18,000$ | `test_edge_cases.py`<br>`test_ec03_subsidy_fractional_2_point_5_kw()` | 2.5 kW Domestic $\rightarrow 60,000 + 9,000 = ₹69,000.00$. | None (✅ CONFIRMED) |
| **EC-04** | Inspection on day 90 is allowed; day 91 causes lapse | `test_edge_cases.py`<br>`test_ec04_inspection_day_90_vs_91_boundary()` | Day 90 $\rightarrow$ Status `INSPECTION_PASSED`; Day 91 $\rightarrow$ Status `LAPSED`. | None (✅ CONFIRMED) |
| **EC-05** | Commissioning on 31 March: previous year's subsidy rate applies | `test_edge_cases.py`<br>`test_ec05_commissioning_31_march_previous_scheme()` | Commissioned March 31 $\rightarrow$ Returns status `PREVIOUS_YEAR_SCHEME_APPLIES`. | Depends on Ambiguity A-09 |
| **EC-06** | Implausible export in a 28-day February | `test_edge_cases.py`<br>`test_ec06_february_28_day_cuf_validation()` | 4 kW plant in 28-day Feb $\rightarrow \text{Ceiling} = 4 \times 24 \times 28 \times 0.25 = 672\text{ kWh}$. Export 673 is `REJECTED`. | None (✅ CONFIRMED) |
| **EC-07** | March settlement with zero bank: no credit note printed | `test_edge_cases.py`<br>`test_ec07_march_settlement_zero_bank_no_credit_note()` | March closing bank 0.00 $\rightarrow$ Credit note function returns `None`; no credit note generated. | None (✅ CONFIRMED) |
| **EC-08** | Credit note larger than April bill: remainder carries forward | `test_edge_cases.py`<br>`test_ec08_credit_note_exceeds_bill_remainder_carries()` | Credit note ₹1,500, April bill ₹600 $\rightarrow$ Balance of ₹900 remains in credit ledger for May. | Depends on Ambiguity A-06 |

---

## 7. Key Implementation Decisions (Proposed)

These architectural choices are formulated by the architect to keep the code modular, bug-free, and easy to explain in viva:

| Decision ID | Implementation Decision | Technical Rationale & Context | Classification |
| :--- | :--- | :--- | :--- |
| **D-01** | **`decimal.Decimal` across all financial & energy variables** | Floating-point IEEE 754 representations cause rounding artifacts (e.g. $0.1 + 0.2 \ne 0.3$). `Decimal` guarantees exact financial accounting. | 🔧 PROPOSED |
| **D-02** | **Standard library `@dataclass` data models** | Zero third-party framework dependencies. Native type hinting, automated equality testing, and clean readability for college defense. | 🔧 PROPOSED |
| **D-03** | **`enum.Enum` for domain states** | Eliminates fragile string comparisons ("domestic" vs "Domestic") across tariffs, reading validations, and subsidy workflows. | 🔧 PROPOSED |
| **D-04** | **Stateless functional calculation engines** | Engines contain zero mutable global state. Pure inputs yield pure outputs, making unit testing trivial and concurrent execution safe. | 🔧 PROPOSED |
| **D-05** | **Decoupled `BillingOrchestrator` workflow coordinator** | Connects individual engines in strict sequential pipeline order without creating tight coupling between engines. | 🔧 PROPOSED |
| **D-06** | **CSV file-driven persistence via native `csv` module** | Human-readable inputs (`consumers.csv`, `readings.csv`) editable in spreadsheet software without SQL database overhead. | 🔧 PROPOSED |
| **D-07** | **Standard CLI output stream with formatted ledger tables** | Generates tabular reports directly to console and optional text audit files without web UI dependencies. | 🔧 PROPOSED |
| **D-08** | **Strict isolation of mandatory vs optional validations** | Mandatory checks enforce specification invariants; optional checks act as defensive input sanity wrappers. | 🔧 PROPOSED |
| **D-09** | **Granular module separation (Single Responsibility Principle)** | Each engine file remains under 200 lines, ensuring code is straightforward for capstone viva presentation. | 🔧 PROPOSED |

---

## 8. Unresolved Ambiguities for Mentor Clarification

> [!CAUTION]
> **Items Requiring Mentor Guidance Before Implementation**
> The following 12 items represent unstated business conventions, potential mathematical paradoxes, or administrative policies in the PS-081 problem statement. They must be presented to your project mentor for formal confirmation:

| Ambiguity ID | Domain Topic | Related Rule | Detailed Problem & Domain Impact | Proposed Architectural Default Pending Mentor Confirmation |
| :--- | :--- | :--- | :--- | :--- |
| **A-01** | **BR-05 Oversized Export Forfeiture Paradox** | BR-05 | Under the verbatim rule text, when $\text{Capacity} > \text{Load}$, exports exceeding 100% of import are forfeited. Thus eligible export is $\min(\text{export}, \text{import})$, which guarantees $E_{net} = \text{import} - \text{eligible\_export} \ge 0$. An oversized plant can **never bank surplus energy**. Is this intentional (punitive policy to stop oversized grid exports), or should excess be evaluated against sanctioned load generation equivalent? | Implement literal rule as written: cap eligible export at import; log all excess as `FORFEITED`; bank addition = 0. |
| **A-02** | **Domestic Slab Calculation Convention (Telescopic vs Non-Telescopic)** | BR-02 | The specification defines slab ranges and rates but does not explicitly specify if billing is progressive marginal (telescopic, charging each slice separately) or non-telescopic (flat slab charging all units at the highest bracket reached). | Propose progressive marginal (telescopic) as default utility standard. Keep modular so non-telescopic can be toggled if requested. |
| **A-03** | **BR-10 Scope of Imputation (Export Only vs Both Readings)** | BR-10 | BR-10 states "the month is estimated using the average of the last 3 accepted months." Because the validation rule checks only export, does the imputation replace only `export_kwh`, or does it replace both `import_kwh` and `export_kwh`? | Propose estimating only `export_kwh` while keeping the measured `import_kwh`, since import was not flagged as implausible. |
| **A-04** | **BR-10 Historical Imputation When $< 3$ Accepted Months Exist** | BR-10 | If a reading is rejected in Month 1, 2, or 3, three historical accepted readings do not exist. Does the system fall back to the average of available accepted months (e.g. 1 or 2 months), use a default CUF (e.g. 15%), or flag the month for manual entry? | Propose averaging available accepted historical months; if zero accepted months exist, use 15% benchmark CUF. |
| **A-05** | **BR-09 Administrative Workflow for Inspection FAIL** | BR-09 | The specification explicitly covers inspection PASS (disburse in 30 days) and lapse ($>90$ days), but does not state the procedure when an inspection is conducted within 90 days and results in FAIL. Can the consumer remediate and re-inspect within the original 90 days? Does FAIL trigger immediate lapse? | Record status as `INSPECTION_FAILED` and halt disbursement pipeline pending mentor policy definition. |
| **A-06** | **Credit Note Offsetting Scope Across Bill Components** | BR-06, BR-11, EC-08 | BR-06 specifies credit notes adjust against future bills; BR-11 specifies they cannot offset late-payment interest. Can credit notes offset **Fixed Charges** and **Electricity Duty**, or can they only offset **Energy Charges**? | Maintain credit note balance tracking independently; propose offsetting (Energy Charges + Fixed Charges + Duty) while leaving Late Interest untouched. |
| **A-07** | **Late Payment Day-Count Basis (30-day Month vs Actual Days)** | BR-11 | BR-11 defines interest as "1.5% per month simple interest (...) prorated by days." Does the daily proration use a standard 30-day commercial month ($1.5\% / 30$), actual days in the billing month ($1.5\% / \text{actual\_days}$), or an annual basis ($18\% / 365$)? | Propose commercial 30-day month convention: $\text{daily\_rate} = 0.015 / 30$. |
| **A-08** | **Consumer to Solar Installation Cardinality** | Functional Req 1 | The specification requires registering consumers and solar installations without specifying if a single consumer can register multiple solar plants across phases or meters. | Propose strict 1-to-1 cardinality for capstone simplicity. If mentor requires 1-to-N, data model can support plant arrays. |
| **A-09** | **Quantitative Tariff Schedule for Edge Case 5 (31 March Commissioning)** | BR-08, EC-05 | Edge Case 5 notes "previous year's subsidy rate applies" for March 31 commissioning, but the specification does not provide the quantitative rate table for that previous scheme. | Engine flags application status as `PREVIOUS_YEAR_SCHEME_APPLIES` and outputs an audit alert without computing a monetary value. |
| **A-10** | **Monetary Rounding & Decimal Precision Protocol** | General Billing | Are intermediate billing components (duty, pro-rated interest, slabs) rounded to 2 decimal places at each intermediate step, or stored at full precision and rounded only at final bill total? Which rounding mode applies (`ROUND_HALF_UP` vs `ROUND_HALF_EVEN`)? | Propose `ROUND_HALF_UP` to 2 decimal places at final bill line items. |
| **A-11** | **Subsidy Re-filing Multiplicity Limits** | BR-09 | If an application lapses a second time, can the consumer re-file multiple times (incurring repeated 10% reductions), or is re-filing strictly permitted only once? | Propose permitting a single re-filing attempt with a one-time 10% penalty. |
| **A-12** | **File Ingestion Schema & Delimiter Standards** | Functional Req 6 | While a file-driven CLI is mandated, specific column naming conventions and CSV delimiters are not specified. | Propose comma-delimited UTF-8 CSV schemas for `consumers.csv`, `installations.csv`, and `readings.csv`. |
