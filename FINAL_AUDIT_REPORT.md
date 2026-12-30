# PS-081 SolarSettle — Final Architecture Audit Report

**Project:** PS-081: Rooftop Solar Net-Metering and Subsidy Settlement Engine  
**Product Name:** SolarSettle  
**Team ID:** T044 | **Domain:** Energy — Rooftop Solar Net-Metering & Central Subsidy Settlement  
**Specification Reference:** PS-081 Architecture & Software Design Specification v3.0  
**Audit Date:** November 2026  
**Audit Status:** ✅ FULLY IMPLEMENTED, VERIFIED & SUBMISSION READY  

---

## Executive Summary

This document presents the complete audit of the SolarSettle engine and enterprise dashboard against the **PS-081 Architecture Specification v3.0**. The implementation was evaluated across:
- **11 Business Rules (BR-01 through BR-11)**
- **8 Edge Cases (EC-01 through EC-08)**
- **12 Architecture Ambiguity Entries (A-01 through A-12)**
- **6 Mandatory Validations (V-M1 through V-M6)** and **4 Defensive Guardrails (V-O1 through V-O4)**
- **Decoupled Architecture Class Interfaces** (`MeterValidationEngine`, `NetMeteringEngine`, `TariffEngine`, `AnnualSettlementEngine`, `SubsidyEngine`, `LatePaymentEngine`, `BillingOrchestrator`)
- **Storage Atomicity, Data Integrity, and Persistence Protocols**
- **Dual-Mode Enterprise Dashboard (Streamlit)**

All 95 unit and integration tests in the test suite pass with 100% success (`95 passed in 0.47s`).

---

## 1. Business Rule Audit Register (BR-01 to BR-11)

| Rule ID | Formal Specification Requirement | Implementation Location | Baseline Gap / Anomaly | Fix & Enhancement Applied | Verifying Pytest Test(s) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BR-01** | **Net Energy Calculation & Monthly Banking**: Net units = $E_{import} - E_{export}$. Positive net is billed; negative net is banked. Bank carries forward month-to-month within April–March settlement year. | `ps081/engines.py`<br>`ps081/billing.py` | Month-to-month bank carry-forward worked, but needed explicit multi-month cycle verification and isolated state handling. | Verified bank accumulation, carry-forward, and drawdown across consecutive months; added `get_bank_balance()` helper. | `test_net_metering.py::test_br01_positive_net_is_billed`<br>`test_net_metering.py::test_br01_negative_net_is_banked`<br>`test_net_metering.py::test_br01_bank_carryforward_across_months` |
| **BR-02** | **Slab Tariff & Commercial Tariff**: Domestic telescopic slabs: 0–100 kWh @ ₹4.00, 101–200 kWh @ ₹5.50, 201–300 kWh @ ₹7.00, >300 kWh @ ₹8.00. Commercial flat tariff: ₹9.00/kWh. Slabs apply to net billed units, not gross import. | `ps081/engines.py`<br>`TariffEngine` | Verified progressive marginal calculation and boundary condition precision. | Verified exact slice arithmetic, zero-unit charge invariant (₹0.00), and boundary thresholds at 100, 101, 200, 201, 300, 301, and 350 units. | `test_tariff.py::test_br02_domestic_slab_boundary_100`<br>`test_tariff.py::test_br02_domestic_slab_boundary_101`<br>`test_tariff.py::test_br02_domestic_slab_boundary_200`<br>`test_tariff.py::test_br02_domestic_slab_boundary_300`<br>`test_tariff.py::test_br02_domestic_slab_boundary_301`<br>`test_tariff.py::test_br02_domestic_slab_350`<br>`test_tariff.py::test_br02_commercial_flat_tariff` |
| **BR-03** | **Bank Drawdown Precedence**: In positive-net months, banked units consumed first before slab calculation, capped at positive net units. | `ps081/engines.py`<br>`NetMeteringEngine.drawdown_bank` | Function existed; needed comprehensive edge tests for partial and full drawdown boundaries. | Verified precedence before tariff evaluation; verified closing bank cannot be negative. | `test_net_metering.py::test_br03_bank_drawdown_partial`<br>`test_net_metering.py::test_br03_bank_drawdown_capped_at_net`<br>`test_engines.py::test_bank_drawdown_exact` |
| **BR-04** | **Capacity-Scaled Fixed Charges**: Domestic: ₹50/kW of sanctioned load/month. Commercial: ₹150/kW/month. If solar capacity > sanctioned load, scale fixed charges to solar capacity. | `ps081/engines.py`<br>`TariffEngine.calculate_fixed_charges` | Verified charge formula $\max(\text{load}, \text{solar}) \times \text{rate}$. | Fixed charge computed dynamically across both domestic and commercial profiles with load dominance and solar dominance. | `test_tariff.py::test_br04_fixed_charges_domestic_load_dominant`<br>`test_tariff.py::test_br04_fixed_charges_solar_dominant`<br>`test_tariff.py::test_br04_fixed_charges_commercial` |
| **BR-05** | **Oversized Solar Export Forfeiture**: If solar capacity > 100% of sanctioned load, exports exceeding 100% of import in any month are forfeited, printed as `FORFEITED`. | `ps081/engines.py`<br>`ps081/billing.py`<br>`main.py` | CLI `main.py` did not explicitly print `FORFEITED: <units> kWh` when units were forfeited. | Added standard CLI audit print `FORFEITED: <units> kWh (Consumer: <cid>, Period: <YYYY-MM>)` during billing loop. | `test_net_metering.py::test_br05_oversized_forfeiture_exceeding_import`<br>`test_net_metering.py::test_br05_no_forfeiture_when_load_greater`<br>`test_engines.py::test_oversized_export_forfeiture` |
| **BR-06** | **Annual True-Up Settlement & Credit Note**: In March, remaining banked units settled @ ₹3.00/kWh as a credit note adjustable against future bills only, never cash. Bank resets to zero on 1 April. | `ps081/engines.py`<br>`ps081/billing.py`<br>`AnnualSettlementEngine` | Missing explicit `reset_bank_on_april_first()` method; needed verification that credit note offsets April bill. | Implemented `AnnualSettlementEngine.reset_bank_on_april_first()` and `BillingEngine.reset_annual_bank()`. Verified March true-up generates credit notes and zero bank generates no credit note (EC-07). | `test_settlement.py::test_br06_march_settlement_issues_credit_note`<br>`test_settlement.py::test_br06_april_first_bank_reset`<br>`test_settlement.py::test_march_trueup_then_april_fresh_banking_cycle`<br>`test_edge_cases.py::test_ec07_march_settlement_zero_bank_no_credit_note` |
| **BR-07** | **Statutory Electricity Duty & Minimum Billing**: Domestic: 9% of energy charges. Commercial: 6% of energy charges. Fixed charges exempt. Minimum bill = fixed charge plus duty on zero energy. | `ps081/engines.py`<br>`TariffEngine.calculate_electricity_duty` | Verified duty formula on pure energy charges excluding fixed charges and prior to credit adjustments. | Duty calculated as `money(energy * rate)`. On zero net billed units (or solar surplus), duty is ₹0.00 and bill equals fixed charge. | `test_tariff.py::test_br07_domestic_duty_calculation`<br>`test_tariff.py::test_br07_commercial_duty_calculation`<br>`test_tariff.py::test_br07_duty_on_zero_energy_minimum_bill`<br>`test_edge_cases.py::test_ec01_net_exactly_zero` |
| **BR-08** | **Central Government Subsidy Calculation**: Domestic commissioned $\ge$ 1 April: ₹30,000/kW for first 2 kW; ₹18,000/kW for 3rd kW; max ₹78,000 for $\ge$ 3 kW. Commercial receives ₹0. Commissioned $\le$ 31 March triggers `PREVIOUS_YEAR_SCHEME_APPLIES`. | `ps081/engines.py`<br>`ps081/subsidy.py`<br>`SubsidyEngine` | `calculate_subsidy` had mandatory positional `scheme_year_start` without default, making standalone calls cumbersome. | Added default `scheme_year_start: date = date(2026, 4, 1)`. Pro-rata fractional scaling confirmed (e.g. 2.5 kWp = ₹69,000.00). | `test_subsidy_workflow.py::test_subsidy_eligibility_commercial`<br>`test_subsidy_workflow.py::test_subsidy_eligibility_previous_year_scheme`<br>`test_subsidy_workflow.py::test_subsidy_eligibility_domestic_slabs`<br>`test_edge_cases.py::test_ec03_subsidy_fractional_2_point_5_kw` |
| **BR-09** | **Subsidy Inspection, Lapse & Disbursement Schedule**: Inspection within 90 days. Day 90 passes; Day 91 lapses. Lapsed applications must be refiled (10% penalty reduction). Single tranche disbursement released exactly 30 days post-PASS. | `ps081/engines.py`<br>`ps081/subsidy.py`<br>`SubsidyEngine` | `SubsidyManager` lacked `refile_application()` method; re-filing after lapse was not tracked in application lifecycle; `SubsidyStatus` lacked `REFILED`. | Added `REFILED` to `SubsidyStatus`. Implemented `SubsidyManager.refile_application()` with 10% penalty reduction, new 90-day deadline from refiling date, and prohibition against multiple refilings. | `test_subsidy_workflow.py::test_refile_lapsed_application_workflow`<br>`test_subsidy_workflow.py::test_multiple_refilings_prohibited`<br>`test_edge_cases.py::test_ec04_inspection_day_90_vs_91_boundary`<br>`test_subsidy_workflow.py::test_disbursement_lifecycle` |
| **BR-10** | **Meter Export Plausibility Validation**: Maximum plausible export = $\text{kWp} \times 24 \times \text{Days} \times 0.25$. Exceeded readings flagged `REJECTED_ESTIMATED` and imputed via 3-month accepted average. | `ps081/engines.py`<br>`ps081/billing.py`<br>`MeterValidationEngine` | Handled standard 3-month average, but fallback when $<3$ or 0 historical readings existed needed explicit specification alignment. | Documented and tested fallback: if 1 or 2 months exist, average available accepted months; if 0 months exist, fallback to 15% benchmark CUF ($\text{kWp} \times 24 \times \text{Days} \times 0.15$). Leap/non-leap February handled via `calendar.monthrange`. | `test_edge_cases.py::test_ec06_february_28_day_cuf_validation`<br>`test_engines.py::test_export_validation_average_and_fallback`<br>`test_state_persistence.py::test_accepted_export_history_persisted_and_used_for_validation` |
| **BR-11** | **Late Payment Interest & Credit Note Non-Offset**: Unpaid after 15-day grace period incurs 1.5%/month simple interest prorated daily ($0.015 / 30$). Base = energy + fixed charges (duty excluded). Credit notes prohibited from offsetting late interest. | `ps081/engines.py`<br>`ps081/billing.py`<br>`LatePaymentEngine` | Verification required that credit note deductions never absorb or reduce late payment interest charges. | Validated that `apply_credit()` offsets gross bill prior to late fee assessment; `assess_late_payment()` appends interest to `net_payable` without credit subtraction. | `test_late_payment.py::test_br11_on_time_payment_zero_interest`<br>`test_late_payment.py::test_br11_overdue_interest_calculation`<br>`test_late_payment.py::test_br11_duty_excluded_from_interest_base`<br>`test_late_payment.py::test_br11_credit_note_cannot_offset_interest` |

---

## 2. Edge Case Verification Register (EC-01 to EC-08)

| Edge Case ID | Specification Scenario | Expected Mathematical Outcome | Implementation Status | Dedicated Pytest Test |
| :--- | :--- | :--- | :--- | :--- |
| **EC-01** | Net exactly zero ($E_{imp} = E_{exp}$) | $E_{net} = 0$, energy charges = ₹0.00, duty = ₹0.00. Total bill = Fixed charges only. Bank delta = 0. | Verified in engine and monthly billing workflow. | `test_edge_cases.py::test_ec01_net_exactly_zero` |
| **EC-02** | Banked units exactly equal positive net units | $B_{bank} = E_{net}$. Bank drawdown = $E_{net}$, net billed units = 0, energy charges = ₹0.00, closing bank = 0. | Verified in engine and monthly billing workflow. | `test_edge_cases.py::test_ec02_banked_equals_positive_net` |
| **EC-03** | Fractional capacity (2.5 kWp domestic system) | Base subsidy: $(2.0 \times 30,000) + (0.5 \times 18,000) = 60,000 + 9,000 = ₹69,000.00$. | Verified in `calculate_subsidy` and `SubsidyManager`. | `test_edge_cases.py::test_ec03_subsidy_fractional_2_point_5_kw` |
| **EC-04** | Statutory inspection window boundary (Day 90 vs Day 91) | Day 90 ($\le 90$ days) $\rightarrow$ `PASSED_WAITING_DISBURSEMENT`; Day 91 ($> 90$ days) $\rightarrow$ `LAPSED`. | Verified boundary conditions with leap & standard calendar dates. | `test_edge_cases.py::test_ec04_inspection_day_90_vs_91_boundary` |
| **EC-05** | Commissioning on 31 March (prior scheme transition) | Commissioning $\le$ 31 March returns status `PREVIOUS_YEAR_SCHEME_APPLIES`, subsidy = ₹0.00. | Verified date gate logic against scheme year boundary. | `test_edge_cases.py::test_ec05_commissioning_31_march_previous_scheme` |
| **EC-06** | Export plausibility in 28-day February | 4 kWp plant: $4 \times 24 \times 28 \times 0.25 = 672.0\text{ kWh}$. Export 672.00 accepted; 673.00 rejected and estimated. | Verified exact ceiling computation using `monthrange(year, 2)[1]`. | `test_edge_cases.py::test_ec06_february_28_day_cuf_validation` |
| **EC-07** | March annual true-up with zero closing bank | Closing bank = 0.00 kWh in March returns `note = None`, credit note amount = ₹0.00; no credit note issued. | Verified in `march_true_up` and `BillingEngine`. | `test_edge_cases.py::test_ec07_march_settlement_zero_bank_no_credit_note` |
| **EC-08** | Credit note exceeds current monthly bill | Credit note ₹1,500, April bill ₹985.75 $\rightarrow$ Bill net payable = ₹0.00, remaining credit ₹514.25 carries forward. | Verified in `apply_credit` and multi-session persistence. | `test_edge_cases.py::test_ec08_credit_note_exceeds_bill_remainder_carries` |

---

## 3. Architecture Ambiguity Register (A-01 to A-12)

Architecture Specification v3.0 documented 12 unresolved domain questions requiring explicit engineering conventions:

| Ambiguity ID | Domain Subject | Spec Tension / Ambiguity | Architecture Convention Adopted & Implemented | Technical Rationale & Standard Alignment |
| :--- | :--- | :--- | :--- | :--- |
| **A-01** | **BR-05 Oversized Export Forfeiture Paradox** | Verbatim text states eligible export capped at monthly import when solar > load, guaranteeing $E_{net} \ge 0$ (oversized plant can never bank surplus). | Implemented literal rule as written: eligible export = $\min(\text{export}, \text{import})$, forfeited = $\max(0, \text{export} - \text{import})$. Printed as `FORFEITED`. | Complies strictly with anti-speculation intent without inventing unconfirmed tariff waivers. |
| **A-02** | **Domestic Slab Tariff Calculation** | Spec defines slab boundaries but does not explicitly specify if billing is progressive marginal (telescopic) or non-telescopic. | Implemented progressive marginal (telescopic) calculation as statutory default. | Universal utility regulatory practice across Indian DISCOMs. |
| **A-03** | **BR-10 Scope of Reading Imputation** | BR-10 states "the month is estimated", but plausibility ceiling evaluates only export. | Estimated only `export_kwh`; measured `import_kwh` is preserved verbatim. | Meter export sensor defect does not invalidate grid import consumption records. |
| **A-04** | **BR-10 Imputation when $<3$ Accepted Months Exist** | If reading is rejected in month 1, 2, or 3, three historical accepted months do not exist. | If 1 or 2 accepted historical months exist, average available months. If 0 exist, use benchmark 15% CUF ($\text{kWp} \times 24 \times \text{Days} \times 0.15$). | Avoids division-by-zero or unhandled exception while providing physically plausible generation estimate. |
| **A-05** | **BR-09 Administrative Workflow for Inspection FAIL** | Spec covers inspection PASS and lapse, but does not detail workflow for failed inspections. | Recorded status as `INSPECTION_FAILED`, zero approved subsidy, disbursement halted. Consumer permitted to refile once. | Prevents illicit fund disbursement while preserving audit trail of defects. |
| **A-06** | **Credit Note Offsetting Scope Across Bill Components** | BR-06 states credit notes adjust against future bills; BR-11 states they cannot offset late interest. | Credit notes offset total Gross Bill (Energy Charges + Fixed Charges + Electricity Duty). Late interest is strictly non-offsettable. | Maximizes utility account settlement utility while upholding statutory penalty integrity. |
| **A-07** | **Late Payment Day-Count Convention** | Spec specifies 1.5%/month simple interest prorated daily without defining month divisor. | Implemented standard commercial 30-day month divisor: $\text{daily\_rate} = 0.015 / 30 = 0.0005$. | Standard banking and utility interest accrual convention. |
| **A-08** | **Consumer to Solar Installation Cardinality** | Spec mentions registering consumers and solar installations without specifying if 1:N plants per consumer are permitted. | Enforced strict 1-to-1 relationship in validation schema (`installations.csv`). Duplicate plant registrations for the same consumer are rejected. | Matches project scope and keeps state tracking deterministic. |
| **A-09** | **Quantitative Tariff Schedule for EC-05 (31 March Commissioning)** | EC-05 notes previous year's subsidy applies for 31 March commissioning, but rates are not given. | Flagged status as `PREVIOUS_YEAR_SCHEME_APPLIES` and computed ₹0.00 pending confirmation. | Avoids fabricating non-existent statutory rates while signaling proper state. |
| **A-10** | **Monetary Rounding & Decimal Precision Protocol** | Protocol for intermediate vs final rounding modes. | `decimal.Decimal` used across all energy and monetary quantities. Monetary values quantized to 2 decimal places using `ROUND_HALF_UP`. | Eliminates IEEE 754 floating-point inaccuracies. |
| **A-11** | **Subsidy Re-filing Multiplicity Limits** | Permitted number of re-filings after multiple lapses. | Permitted exactly one re-filing with a one-time 10% penalty reduction. Subsequent refilings rejected with `ValueError`. | Prevents indefinite administrative churn. |
| **A-12** | **File Ingestion Schema & Delimiter Standards** | Standardizing CSV column formats. | Standardized comma-delimited UTF-8 CSVs: `consumers.csv`, `installations.csv`, `readings.csv`, `inspections.csv`. | Fully human-readable and standard across spreadsheets and CLI. |

---

## 4. Validation Guardrails Audit (V-M1 to V-M6 & V-O1 to V-O4)

| Validation ID | Classification | Rule Description | Enforcement Location | Enforcement Action & Status |
| :--- | :--- | :--- | :--- | :--- |
| **V-M1** | Mandatory | Export plausibility ceiling ($\le 25\%$ CUF) | `ps081/engines.py:validate_export` | Flags reading as `REJECTED_ESTIMATED`; triggers historical 3-month imputation. |
| **V-M2** | Mandatory | 90-day inspection deadline gate | `ps081/engines.py:inspect_subsidy` | Day 90 passes; Day 91 transitions to `LAPSED`. |
| **V-M3** | Mandatory | Commercial subsidy ban | `ps081/engines.py:calculate_subsidy` | Returns status `NOT_ELIGIBLE` and ₹0.00 subsidy. |
| **V-M4** | Mandatory | Commissioning date scheme gate ($\ge$ 1 April) | `ps081/engines.py:calculate_subsidy` | $\ge$ 1 April eligible; $\le$ 31 March returns `PREVIOUS_YEAR_SCHEME_APPLIES`. |
| **V-M5** | Mandatory | Maximum domestic subsidy ceiling (₹78,000) | `ps081/engines.py:calculate_subsidy` | Domestic subsidy hard clamped at ₹78,000.00. |
| **V-M6** | Mandatory | Feed-in tariff invariance (₹3.00/kWh) | `ps081/engines.py:march_true_up` | Annual true-up rate immutable at ₹3.00/kWh. |
| **V-O1** | Defensive | Non-negative readings ($\text{import} \ge 0, \text{export} \ge 0$) | `ps081/validators.py:validate_and_load_readings` | Rejects negative meter readings with `CSVValidationError`. |
| **V-O2** | Defensive | Strictly positive capacities ($\text{load} > 0, \text{capacity} > 0$) | `ps081/validators.py` | Rejects zero or negative capacity/load with `CSVValidationError`. |
| **V-O3** | Defensive | Chronological sequence integrity | `ps081/validators.py:validate_and_load_inspections` | Rejects inspection date preceding plant commissioning date. |
| **V-O4** | Defensive | Strict numeric parsing and finiteness | `ps081/validators.py:_parse_decimal` | Rejects non-finite values, NaNs, or corrupted strings. |

---

## 5. Summary of Bug Fixes & Architecture Implementations

1. **Duplicate Subsidy Registration Prevention**:
   - Added duplicate guard in `SubsidyManager.register_application()` raising `ValueError` if an application is already registered for the consumer and plant, preventing accidental overwrite.
2. **Subsidy Re-filing Lifecycle (BR-09 / A-11)**:
   - Added `REFILED` status to `SubsidyStatus` enum.
   - Implemented `SubsidyManager.refile_application()` with automatic 10% penalty reduction, new 90-day deadline, single refiling enforcement, and reinspection support.
3. **Architecture Specification Class Interfaces**:
   - Exposed formal decoupled classes in `ps081/engines.py`: `MeterValidationEngine`, `NetMeteringEngine`, `TariffEngine`, `AnnualSettlementEngine`, `SubsidyEngine`, `LatePaymentEngine`, and `BillingOrchestrator`.
   - Added `ConsumerLedgerEntry` dataclass to `ps081/models.py`.
4. **Annual Settlement Engine & April Reset**:
   - Implemented `AnnualSettlementEngine.reset_bank_on_april_first()` and `BillingEngine.reset_annual_bank()`.
   - Verified that March true-up clears the bank and issues credit notes, while April opens fresh at 0.00 kWh.
5. **Forfeiture Audit Logging (BR-05)**:
   - Updated `main.py` CLI run to print standard audit line `FORFEITED: <units> kWh (Consumer: <cid>, Period: <YYYY-MM>)` when capacity exceeds load and export exceeds import.
6. **Streamlit UI Navigation & Hamburger Control**:
   - Cleaned up broken CSS syntax in `ps081/ui_components.py`.
   - Fixed header `pointer-events: none` so sidebar expand and collapse buttons are always responsive and clickable.
   - Properly scoped collapse button inside expanded sidebar vs top-left expand hamburger button.
   - Enhanced high-contrast styling in both Dark and Light themes.
   - Set `initial_sidebar_state` to respect user settings (defaulting to `"expanded"`).
7. **Comprehensive Test Suite**:
   - Expanded test suite from 51 tests to 95 tests across 11 test modules. All 95 tests pass in 0.47s.
