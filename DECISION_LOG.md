# T044–PS-081 | Design and decision log

Extracted from the project’s existing Architecture v3 and Final Audit Report. Proposed choices remain labeled proposed; no mentor approval is implied.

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

## Implementation audit record (as documented)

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
