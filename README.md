# PS-081 — SolarSettle: Rooftop Solar Net-Metering & Subsidy Settlement Engine

**Team ID:** T044 | **Language:** Python 3.10+ | **Domain:** Energy — Rooftop Solar Net-Metering & Central Subsidy Settlement  
**Architecture Specification:** Version 3.0  
**Test Suite:** 95 Tests Passed (100% Pass Rate)  

SolarSettle is an enterprise-grade calculation engine, persistent state ledger, and interactive web application designed for power distribution utilities (DISCOMs) and consumers to process solar net-metering bills, energy banking ledgers, and Direct Benefit Transfer (DBT) capital subsidies in compliance with Central Government regulations.

---

## 1. System Architecture & Design Principles

SolarSettle follows the decoupled, pure Python 3.10 architecture specified in **PS-081 Architecture Specification v3.0**:

- **Exact Financial Precision**: Built entirely on Python's `decimal.Decimal` module with `ROUND_HALF_UP` monetary rounding to eliminate IEEE 754 floating-point inaccuracies.
- **Stateless Functional Computing Engines**: Core calculation engines (`MeterValidationEngine`, `NetMeteringEngine`, `TariffEngine`, `AnnualSettlementEngine`, `SubsidyEngine`, `LatePaymentEngine`) are stateless, pure-input/pure-output services.
- **Workflow Orchestration**: `BillingOrchestrator` coordinates reading validation, net calculation, banking drawdowns, tariff evaluation, statutory duty, credit offsets, and March true-up.
- **Persistent State Management**: Atomic, fsync-flushed file writes prevent data corruption during power interruptions or concurrent writes. State persists across application restarts in human-readable JSON formats (`billing_state.json`, `subsidy_ledger.json`, `user_settings.json`).
- **Comprehensive Defensive Validation**: All input CSVs are validated for referential integrity, numeric boundaries, non-negativity, and chronology prior to executing any billing or modifying any persistent files.

---

## 2. Key Features & Business Rules

### 2.1 Net-Metering & Energy Banking (BR-01, BR-03, BR-05, BR-06)
- **Net Energy Accounting**: Monthly net units calculated as $E_{net} = E_{import} - E_{export}$. Positive net flows to billing; negative net accumulates into the consumer's energy bank.
- **Bank Drawdown Precedence**: In deficit months, accumulated banked units are drawn down first to offset consumption before slab tariffs are applied.
- **April–March Settlement Cycle**: Banking rolls forward across months within the financial year.
- **March Annual True-Up**: In March, remaining banked energy is settled at ₹3.00/kWh as a non-cash Credit Note adjustable against future electricity bills. On 1 April, the energy bank resets to zero.
- **Oversized Solar Forfeiture**: If installed solar capacity (kWp) exceeds 100% of sanctioned load (kW), exports exceeding 100% of monthly import are not banked. They are non-compensably forfeited and logged as `FORFEITED`.

### 2.2 Tariff Slabs & Statutory Charges (BR-02, BR-04, BR-07, BR-11)
- **Domestic Telescopic Slabs**:
  - Slab 1 (0 to 100 kWh): ₹4.00 / kWh
  - Slab 2 (101 to 200 kWh): ₹5.50 / kWh
  - Slab 3 (201 to 300 kWh): ₹7.00 / kWh
  - Slab 4 (> 300 kWh): ₹8.00 / kWh
- **Commercial Flat Tariff**: Flat ₹9.00 / kWh across all net billed units.
- **Capacity-Scaled Fixed Charges**:
  - Domestic: ₹50.00 per kW per month
  - Commercial: ₹150.00 per kW per month
  - Computed on $\max(\text{Sanctioned Load}, \text{Solar Capacity})$.
- **Electricity Duty**:
  - Domestic: 9% of energy charges
  - Commercial: 6% of energy charges
  - Fixed charges are completely exempt. On zero energy charges, duty is ₹0.00 (minimum bill = fixed charge).
- **Late Payment Interest**:
  - 15-day grace period from bill issue date.
  - 1.5% per month simple interest, prorated daily ($0.015 / 30 \times \text{overdue days}$) assessed on (energy charges + fixed charges). Duty is excluded.
  - Credit notes strictly cannot offset late payment interest.

### 2.3 Meter Reading Plausibility & Imputation (BR-10)
- **25% CUF Ceiling Validation**: Maximum plausible monthly export is validated against physical solar generation limits:
  $$\text{Ceiling} = \text{Capacity (kWp)} \times 24 \times \text{Days in Month} \times 0.25$$
- **Leap & Standard February Support**: 28 days in non-leap years (672 kWh for 4 kWp); 29 days in leap years (696 kWh for 4 kWp).
- **Historical Average Fallback**: Exceeded readings are flagged as `REJECTED_ESTIMATED` and imputed using the average of up to the last 3 accepted historical months. If $< 3$ months exist, available months are averaged; if 0 months exist, a 15% benchmark CUF is used. Only export is estimated; measured import is preserved.

### 2.4 Central Government Solar Subsidy Workflow (BR-08, BR-09)
- **Domestic Eligibility**: Commercial systems receive ₹0.00 subsidy (`NOT_ELIGIBLE`). Systems commissioned on or after 1 April qualify for current central scheme rates; prior dates return `PREVIOUS_YEAR_SCHEME_APPLIES`.
- **Progressive Subsidy Slabs**:
  - First 2 kWp ($0 < C \le 2.0$): ₹30,000 / kWp
  - Third kWp ($2.0 < C \le 3.0$): ₹18,000 / kWp
  - Systems $> 3.0$ kWp: Capped at maximum ₹78,000.00
- **90-Day Inspection Window**: Site inspection must occur within 90 calendar days of commissioning. Day 90 is valid (`PASSED`); Day 91 causes the application to `LAPSE`.
- **Re-filing Workflow**: Lapsed or failed applications can be refiled with a permanent 10% penalty reduction, resetting the 90-day window. Multiple refilings are prohibited.
- **30-Day Escrow Delay & DBT Disbursement**: Released in a single tranche exactly 30 days after an inspection `PASS`.

---

## 3. Installation & Requirements

Python 3.10 or higher is required.

```bash
# Clone or navigate to the project directory
cd ps081_project

# Install required dependencies
python -m pip install -r requirements.txt
```

### Dependencies:
- `pandas`: Data manipulation and tabular reporting.
- `streamlit`: Enterprise web dashboard.
- `pytest`: Unit and integration testing framework.
- Standard Library: `decimal`, `dataclasses`, `datetime`, `calendar`, `json`, `csv`, `pathlib`, `uuid`.

---

## 4. Running the CLI Settlement Engine

The batch CLI engine validates all inputs, runs net-metering settlement, executes subsidy lifecycle logic, and persists updated states:

```bash
# 1. Standard batch run (loads and updates data/billing_state.json and data/subsidy_ledger.json)
python main.py --data-dir data

# 2. Custom state and output file locations
python main.py --data-dir data --state-file custom/billing_state.json --subsidy-file custom/subsidy_ledger.json --subsidy-report custom/subsidy_report.csv

# 3. Pure in-memory run (does not read or write persistent state files)
python main.py --data-dir data --no-state
```

### Input CSV Specifications:

All input CSV files reside in `--data-dir` (default: `data`):

1. **`consumers.csv`** (Mandatory):
   - Headers: `consumer_id,name,category,sanctioned_load_kw`
   - Example: `C001,Anand Sharma,DOMESTIC,3.0`
2. **`installations.csv`** (Mandatory):
   - Headers: `plant_id,consumer_id,capacity_kwp,commissioning_date`
   - Example: `P001,C001,2.5,2026-04-10`
3. **`readings.csv`** (Mandatory):
   - Headers: `consumer_id,year,month,import_kwh,export_kwh`
   - Example: `C001,2026,4,200.0,120.0`
4. **`inspections.csv`** (Optional):
   - Headers: `consumer_id,inspection_date,passed,is_refiled,remarks`
   - Example: `C001,2026-05-15,true,false,System verified`

### Output Files Generated:

- `data/bills_output.csv`: Complete net-metering monthly billing statements with import, export, bank movements, slab breakdown, duty, and net payable.
- `data/billing_state.json`: Persistent consumer ledger tracking active banked surplus (`energy_bank_kwh`), March true-up credit balances (`credit_balance`), and accepted export history (`accepted_export_history`).
- `data/subsidy_report.csv`: Complete lifecycle report of all subsidy applications, approved amounts, deadlines, and disbursement dates.
- `data/subsidy_ledger.json`: Persistent ledger of subsidy applications, inspection outcomes, and DBT payout schedules.

---

## 5. Launching the SolarSettle Web Dashboard

Launch the full-featured enterprise web dashboard powered by Streamlit:

```bash
python -m streamlit run app.py
```

Access the dashboard at:
- **Local URL:** [http://localhost:8501](http://localhost:8501)
- **Network URL:** `http://<your-lan-ip>:8501`

### Dashboard Sections:
1. **Executive Overview (Dashboard)**: Real-time status badge, system notification center (overdue inspections, expiring deadlines, pending disbursements), quick actions (onboard consumer, submit reading, record inspection), global search, 8 high-contrast KPI cards, generation flow charts, and active bank reserves.
2. **Consumer Management**: Searchable and filterable master directory, solar capacity compliance verification (Cap $\le$ Load vs Forfeiture Active), 3-card consumer system inspector, and onboarding registration form.
3. **Billing & Settlement**: Filterable monthly settlement statements table, certified totals financial summary, late payment interest calculator, meter reading submission form with CUF ceiling breach validation, and persistent bank/credit inspection table.
4. **Subsidy Management**: Central subsidy applications ledger, 90-day inspection deadline monitor (with urgency status and one-click lapse action), field inspection recording form (PASS/FAIL/Refile), and scheduled vs completed DBT disbursement tables.
5. **Reports & Analytics**: Certified data export hub (one-click CSV downloads), monthly aggregated summaries with financial breakdowns, energy surplus added vs bank drawn trend charts, monthly revenue composition charts, and statutory regulatory references.
6. **Settings & Customization**: Appearance (Light Mode / Dark Mode, Comfortable / Compact layout density), dashboard widget visibility toggles, regional localization (INR currency, YYYY-MM-DD or DD-MM-YYYY dates), and persistent configuration export to `data/user_settings.json`.

---

## 6. Running Tests

Execute the comprehensive test suite:

```bash
py -m pytest -v
```

### Test Coverage Highlights (95 Tests Total):
- `tests/test_edge_cases.py`: Dedicated tests for all 8 specification edge cases (EC-01 through EC-08).
- `tests/test_net_metering.py`: Net calculation, positive/negative billing, bank carry-forward, drawdown precedence, oversized forfeiture, multi-month continuous cycles.
- `tests/test_tariff.py`: Domestic telescopic slab boundaries (100, 101, 200, 201, 300, 301, 350), commercial flat tariff, fixed charges, domestic & commercial electricity duty, zero energy duty.
- `tests/test_settlement.py`: March annual settlement @ ₹3.00/kWh, April bank reset to 0.00, credit note deductions across bill components.
- `tests/test_late_payment.py`: 15-day grace period boundary, daily prorated simple interest ($0.015/30$), duty exclusion, credit note non-offset enforcement.
- `tests/test_subsidy_workflow.py`: Domestic and commercial eligibility, 90-day inspection deadline tracking, lapse on day 91, failed inspection recording, 10% penalty on refiling, prohibition against multiple refilings, duplicate application prevention, 30-day DBT delay, ledger persistence.
- `tests/test_state_persistence.py`: Atomic state save/load, bank/credit note survival across restarts, multi-consumer independence, corrupt state handling.
- `tests/test_validation.py`: Schema validation, empty field checks, duplicate checks, numeric bounds, chronological sequence integrity, atomic validation failure without file corruption.
- `tests/test_dashboard_data.py`: Metric summaries, quick onboarding, reading submissions, inspection recording, monthly billing aggregations, late fee calculations.
- `tests/test_settings.py`: User settings persistence, format helpers, system alert notifications.
- `tests/test_ui_components.py`: Dynamic theme CSS tokens, SVG rendering, full-width responsive layout.

---

## 7. Documented Business Rule Conventions (Ambiguity Register)

In accordance with PS-081 Architecture Specification v3.0, all unstated domain conventions and administrative policies are formally documented and implemented with sensible engineering defaults:

1. **BR-05 Oversized Export Forfeiture (A-01)**: Implemented literally as written. When solar capacity > sanctioned load, eligible export is capped at monthly import; all excess export is forfeited and logged as `FORFEITED`. Bank addition is zero.
2. **Domestic Slab Billing (A-02)**: Progressive marginal (telescopic) calculation is implemented as the standard utility default.
3. **Imputation Scope (A-03)**: Only implausible export readings are imputed; measured import consumption is preserved.
4. **Historical Imputation Fallback (A-04)**: Up to 3 latest accepted historical months are averaged. If $< 3$ months exist, available months are averaged; if 0 months exist, benchmark 15% CUF ($\text{kWp} \times 24 \times \text{Days} \times 0.15$) is used.
5. **Inspection Failure Workflow (A-05)**: Status recorded as `INSPECTION_FAILED`; approved subsidy is ₹0.00; disbursement is halted pending refiling.
6. **Credit Note Offsetting Scope (A-06)**: Credit notes offset total Gross Bill (Energy Charges + Fixed Charges + Electricity Duty). Late payment interest is strictly non-offsettable.
7. **Late Payment Day Divisor (A-07)**: Commercial 30-day month convention is applied ($\text{daily rate} = 0.015 / 30 = 0.0005$).
8. **Consumer to Plant Cardinality (A-08)**: Enforced strict 1-to-1 relationship in validation schema.
9. **Prior Scheme Commissioning (A-09)**: Commissioning $\le$ 31 March returns status `PREVIOUS_YEAR_SCHEME_APPLIES` with ₹0.00 computed pending rate confirmation.
10. **Monetary Precision (A-10)**: Full `Decimal` arithmetic; line items quantized to 2 decimal places using `ROUND_HALF_UP`.
11. **Subsidy Re-filing Limits (A-11)**: Exactly one re-filing attempt with a one-time 10% penalty reduction is permitted. Subsequent refilings are rejected.
12. **CSV Schemas (A-12)**: Standard comma-delimited UTF-8 format across all input and output files.

---

## 8. Team Deliverables

- `FINAL_AUDIT_REPORT.md`: Comprehensive audit mapping against all 11 business rules, 8 edge cases, 12 ambiguities, and validation checks.
- `FINAL_TEST_REPORT.md`: Certified test execution report covering all 95 tests with 100% pass rate.
- `README.md`: System overview, setup, CLI execution, dashboard instructions, and regulatory assumptions.
