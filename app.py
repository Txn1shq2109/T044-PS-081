from datetime import date, timedelta, datetime
from decimal import Decimal
from pathlib import Path
import io
import json
import pandas as pd
import streamlit as st

from ps081.models import Category, SubsidyStatus, ZERO
from ps081.dashboard_data import (
    get_dashboard_summary,
    add_consumer_and_installation,
    add_meter_reading_and_recompute,
    record_dashboard_inspection,
    get_monthly_billing_summary,
    calculate_bill_late_fee,
    get_inspection_deadline_tracker,
    get_disbursement_tracker,
)
from ps081.validators import (
    validate_all_inputs,
    validate_and_load_consumers,
    validate_and_load_installations,
    validate_and_load_readings,
)
from ps081.subsidy import SubsidyManager
from ps081.storage import load_state
from ps081.settings import (
    load_user_settings,
    save_user_settings,
    format_currency_value,
    format_date_value,
)
from ps081.notifications import get_system_notifications
from ps081.ui_components import (
    get_theme_css,
    render_drawer_script,
    render_sidebar_brand,
    render_sidebar_system_status,
    render_page_header,
    render_kpi_card,
    render_status_pill,
    render_notification_banner,
)
import streamlit.components.v1 as components
import main


DATA_DIR = Path("data")
SETTINGS_FILE = DATA_DIR / "user_settings.json"

# ------------------------------------------------------------------------------
# 1. State & Persistent Settings Initialization
# ------------------------------------------------------------------------------
if "user_settings" not in st.session_state:
    st.session_state.user_settings = load_user_settings(SETTINGS_FILE)

settings = st.session_state.user_settings
current_theme = settings.get("theme", "light")
layout_density = settings.get("layout_density", "comfortable")
date_format_pref = settings.get("date_format", "YYYY-MM-DD")
currency_pref = settings.get("currency_symbol", "INR")

# Set Page Config (Sidebar starts collapsed to display full-screen dashboard with hamburger button)
st.set_page_config(
    page_title="SolarSettle – Rooftop Solar Net-Metering & Subsidy Platform",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed" if settings.get("sidebar_collapsed", False) else "expanded",
)

# Inject Dynamic Theme-Aware CSS
st.markdown(get_theme_css(theme=current_theme, layout_density=layout_density), unsafe_allow_html=True)

# Inject Slide-Out Drawer Script (handles click-outside backdrop & auto-close)
components.html(render_drawer_script(theme=current_theme), height=0, width=0)


# ------------------------------------------------------------------------------
# 2. Executive Slide-Out Navigation Drawer (Dual Theme Compliant)
# ------------------------------------------------------------------------------
with st.sidebar:
    st.markdown(render_sidebar_brand(theme=current_theme), unsafe_allow_html=True)

    # Theme Switcher Controls
    ctrl_col1, ctrl_col2 = st.columns(2)
    with ctrl_col1:
        is_light = current_theme == "light"
        if st.button("☀️ Light", use_container_width=True, type="primary" if is_light else "secondary"):
            if current_theme != "light":
                st.session_state.user_settings["theme"] = "light"
                save_user_settings(SETTINGS_FILE, st.session_state.user_settings)
                st.rerun()

    with ctrl_col2:
        is_dark = current_theme == "dark"
        if st.button("🌙 Dark", use_container_width=True, type="primary" if is_dark else "secondary"):
            if current_theme != "dark":
                st.session_state.user_settings["theme"] = "dark"
                save_user_settings(SETTINGS_FILE, st.session_state.user_settings)
                st.rerun()

    st.markdown("<hr>", unsafe_allow_html=True)

    # Navigation Menu
    nav_options = [
        "Dashboard",
        "Consumer Management",
        "Billing & Settlement",
        "Subsidy Management",
        "Reports & Analytics",
        "Settings",
    ]

    default_nav_idx = 0
    default_page = settings.get("default_landing_page", "Dashboard")
    if "nav_initialized" not in st.session_state and default_page in nav_options:
        default_nav_idx = nav_options.index(default_page)
        st.session_state.nav_initialized = True

    menu = st.radio(
        "Navigation",
        nav_options,
        index=default_nav_idx,
        label_visibility="collapsed",
    )

    st.markdown("<hr>", unsafe_allow_html=True)

    # System Status Monitor
    consumer_count = 0
    reading_count = 0
    try:
        consumers_val, _, readings_val, _ = validate_all_inputs(DATA_DIR)
        consumer_count = len(consumers_val)
        reading_count = len(readings_val)
    except Exception:
        pass

    st.markdown(render_sidebar_system_status(consumer_count, reading_count, theme=current_theme), unsafe_allow_html=True)

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
    if st.button("Sync Settlement Engine", use_container_width=True):
        try:
            main.run(DATA_DIR)
            st.session_state.user_settings["last_updated"] = datetime.now().isoformat()
            save_user_settings(SETTINGS_FILE, st.session_state.user_settings)
            st.toast("Settlement cycle synchronized successfully.", icon="✅")
            st.rerun()
        except Exception as e:
            st.error(f"Sync error: {e}")

    st.markdown(
        f"""
        <div style="font-size: 11px; color: {'#94a3b8' if current_theme == 'dark' else '#64748b'}; margin-top: 20px; text-align: center; letter-spacing: 0.2px;">
            SolarSettle SaaS • v3.1<br>Architecture Compliant
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==============================================================================
# SECTION 1: DASHBOARD
# ==============================================================================
if menu == "Dashboard":
    # Header Banner
    header_col1, header_col2 = st.columns([3, 1])
    with header_col1:
        st.markdown(
            render_page_header(
                title="Executive Overview & Analytics",
                subtitle="Real-time net-metering settlement, energy bank reserves, and DBT subsidy pipeline.",
                badge_text="Live Settlement Active",
                theme=current_theme,
            ),
            unsafe_allow_html=True,
        )
    with header_col2:
        # Date Filter
        filter_period = st.selectbox(
            "Filter Period",
            ["All-Time Settlement", "Year 2026", "Month 04/2026", "Month 05/2026"],
            label_visibility="collapsed",
        )

    # 1. Notification Center (If enabled in settings)
    if settings.get("show_notifications", True):
        notifications = get_system_notifications(DATA_DIR)
        if notifications:
            with st.expander(f"System Alerts & Notifications ({len(notifications)})", expanded=False):
                for notif in notifications:
                    st.markdown(render_notification_banner(notif, theme=current_theme), unsafe_allow_html=True)

    # 2. Quick Action Panel
    st.markdown("""
    <div class="saas-panel">
        <div class="saas-panel-header">
            <span>Quick Action Center</span>
            <span class="saas-badge badge-emerald">Direct Execution</span>
        </div>
    """, unsafe_allow_html=True)

    qa_col1, qa_col2, qa_col3 = st.columns(3)
    with qa_col1:
        with st.popover("➕ Add Consumer & Plant", use_container_width=True):
            st.markdown("##### Quick Consumer Onboarding")
            with st.form("quick_add_consumer_form"):
                q_cid = st.text_input("Consumer ID", value=f"C{consumer_count+1:03d}").strip()
                q_name = st.text_input("Consumer Name", placeholder="e.g. Anand Sharma").strip()
                q_cat = st.selectbox("Tariff Category", ["DOMESTIC", "COMMERCIAL"])
                q_load = st.number_input("Sanctioned Load (kW)", min_value=0.5, max_value=500.0, value=3.0, step=0.5)
                q_pid = st.text_input("Plant ID", value=f"P{consumer_count+1:03d}").strip()
                q_cap = st.number_input("Solar Capacity (kWp)", min_value=0.5, max_value=500.0, value=2.5, step=0.5)
                q_comm = st.date_input("Commissioning Date", value=date.today())
                if st.form_submit_button("Register & Initialize Subsidy", use_container_width=True):
                    try:
                        add_consumer_and_installation(DATA_DIR, q_cid, q_name, q_cat, Decimal(str(q_load)), q_pid, Decimal(str(q_cap)), q_comm)
                        st.success(f"Registered {q_cid} successfully!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")

    with qa_col2:
        with st.popover("⚡ Record Meter Reading", use_container_width=True):
            st.markdown("##### Quick Reading Submission")
            try:
                all_c = validate_and_load_consumers(DATA_DIR / "consumers.csv")
                c_opts = sorted(all_c.keys())
            except Exception:
                c_opts = []
            with st.form("quick_reading_form"):
                qr_cid = st.selectbox("Consumer", c_opts)
                qr_yr = st.number_input("Year", min_value=2024, max_value=2030, value=2026)
                qr_mo = st.selectbox("Month", list(range(1, 13)), index=5)
                qr_imp = st.number_input("Grid Import (kWh)", min_value=0.0, value=200.0, step=10.0)
                qr_exp = st.number_input("Solar Export (kWh)", min_value=0.0, value=120.0, step=10.0)
                if st.form_submit_button("Submit & Recalculate Bills", use_container_width=True):
                    try:
                        add_meter_reading_and_recompute(DATA_DIR, qr_cid, qr_yr, qr_mo, Decimal(str(qr_imp)), Decimal(str(qr_exp)))
                        st.success("Reading processed and bills recalculated!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")

    with qa_col3:
        with st.popover("🔍 Record Field Inspection", use_container_width=True):
            st.markdown("##### Quick Inspection Certification")
            subsidy_mgr = SubsidyManager(ledger_file=DATA_DIR / "subsidy_ledger.json")
            pending_for_cert = [a for a in subsidy_mgr.get_all_applications() if a.status == SubsidyStatus.PENDING_INSPECTION]
            if not pending_for_cert:
                st.info("No applications awaiting inspection.")
            else:
                with st.form("quick_inspection_form"):
                    qi_aid = st.selectbox("Application", [a.application_id for a in pending_for_cert])
                    qi_date = st.date_input("Inspection Date", value=date.today())
                    qi_pass = st.selectbox("Result", ["PASS", "FAIL"]) == "PASS"
                    qi_refiled = st.checkbox("Refiled Inspection (-10%)", value=False)
                    qi_rem = st.text_input("Remarks", value="Field certification verified")
                    if st.form_submit_button("Record Outcome", use_container_width=True):
                        try:
                            record_dashboard_inspection(DATA_DIR, qi_aid, qi_date, qi_pass, qi_refiled, qi_rem)
                            st.success("Inspection outcome recorded!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")

    st.markdown("</div>", unsafe_allow_html=True)

    # 3. Global Search Across Consumers, Bills, and Subsidies
    search_query = st.text_input("🔍 Global Search across consumers, bills, solar plants, and subsidies", placeholder="Type consumer ID (C001), name, bill cycle, status, or plant ID...", label_visibility="collapsed")

    if search_query.strip():
        q = search_query.strip().lower()
        st.markdown(f"##### Search Results for: *'{search_query}'*")
        sr_tab1, sr_tab2, sr_tab3 = st.tabs(["Consumers & Plants", "Billing Statements", "Subsidy Applications"])

        with sr_tab1:
            try:
                c_dict = validate_and_load_consumers(DATA_DIR / "consumers.csv")
                inst_dict = validate_and_load_installations(DATA_DIR / "installations.csv", c_dict)
                matched_c = []
                for cid, c in c_dict.items():
                    inst = inst_dict.get(cid)
                    if (q in cid.lower() or q in c.name.lower() or q in c.category.value.lower() or
                            (inst and (q in inst.plant_id.lower() or q in str(inst.capacity_kwp)))):
                        matched_c.append({
                            "Consumer ID": c.consumer_id,
                            "Name": c.name,
                            "Category": c.category.value,
                            "Sanctioned Load (kW)": f"{c.sanctioned_load_kw:.2f}",
                            "Plant ID": inst.plant_id if inst else "N/A",
                            "Capacity (kWp)": f"{inst.capacity_kwp:.2f}" if inst else "N/A",
                        })
                if matched_c:
                    st.dataframe(pd.DataFrame(matched_c), use_container_width=True, hide_index=True)
                else:
                    st.info("No matching consumers or solar plants.")
            except Exception as e:
                st.error(f"Search error: {e}")

        with sr_tab2:
            bills_f = DATA_DIR / "bills_output.csv"
            if bills_f.is_file():
                df_b_search = pd.read_csv(bills_f)
                matched_b = df_b_search[
                    df_b_search["consumer_id"].str.lower().str.contains(q)
                    | df_b_search["reading_status"].str.lower().str.contains(q)
                    | df_b_search["year"].astype(str).str.contains(q)
                    | df_b_search["month"].astype(str).str.contains(q)
                ]
                if not matched_b.empty:
                    st.dataframe(matched_b, use_container_width=True, hide_index=True)
                else:
                    st.info("No matching billing statements.")

        with sr_tab3:
            sub_mgr = SubsidyManager(ledger_file=DATA_DIR / "subsidy_ledger.json")
            matched_subs = []
            for app in sub_mgr.get_all_applications():
                if (q in app.application_id.lower() or q in app.consumer_id.lower() or
                        q in app.plant_id.lower() or q in app.status.value.lower()):
                    matched_subs.append({
                        "Application ID": app.application_id,
                        "Consumer ID": app.consumer_id,
                        "Status": app.status.value,
                        "Base Subsidy": f"₹{app.base_subsidy_amount:,.2f}",
                        "Approved Subsidy": f"₹{app.approved_subsidy_amount:,.2f}",
                    })
            if matched_subs:
                st.dataframe(pd.DataFrame(matched_subs), use_container_width=True, hide_index=True)
            else:
                st.info("No matching subsidy applications.")

        st.divider()

    # 4. KPI Cards (If enabled in settings)
    if settings.get("show_kpi_cards", True):
        try:
            summary = get_dashboard_summary(DATA_DIR)
        except Exception as e:
            st.error(f"Dashboard summary error: {e}")
            st.stop()

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.markdown(
                render_kpi_card(
                    title="Registered Consumers",
                    value=f"{summary['total_consumers']}",
                    subtext=f"<strong>{summary['domestic_consumers']}</strong> Domestic • <strong>{summary['commercial_consumers']}</strong> Commercial",
                    icon_name="users",
                    bg_color="#ecfdf5",
                    border_accent="#10b981",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        with col2:
            st.markdown(
                render_kpi_card(
                    title="Installed Solar Capacity",
                    value=f"{summary['total_solar_capacity_kwp']:.1f} <span style='font-size: 15px; font-weight: 500; color: #64748b;'>kWp</span>",
                    subtext="Total Grid-Tied Systems",
                    icon_name="sun",
                    bg_color="#fffbeb",
                    border_accent="#f59e0b",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        with col3:
            st.markdown(
                render_kpi_card(
                    title="Total Energy Flow",
                    value=f"{summary['total_export_kwh']:,.0f} <span style='font-size: 15px; font-weight: 500; color: #64748b;'>kWh Export</span>",
                    subtext=f"vs {summary['total_import_kwh']:,.0f} kWh Grid Import",
                    icon_name="arrow_flow",
                    bg_color="#f5f3ff",
                    border_accent="#8b5cf6",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        with col4:
            st.markdown(
                render_kpi_card(
                    title="Active Banked Units",
                    value=f"{summary['total_banked_kwh']:,.1f} <span style='font-size: 15px; font-weight: 500; color: #64748b;'>kWh</span>",
                    subtext="Solar Surplus Carried Forward",
                    icon_name="battery",
                    bg_color="#ecfdf5",
                    border_accent="#059669",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

        col5, col6, col7, col8 = st.columns(4)
        with col5:
            st.markdown(
                render_kpi_card(
                    title="Subsidies Pending",
                    value=format_currency_value(summary['total_subsidy_pending'], currency_pref),
                    subtext="Awaiting Inspection / Payout",
                    icon_name="clock",
                    bg_color="#eff6ff",
                    border_accent="#0284c7",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        with col6:
            st.markdown(
                render_kpi_card(
                    title="Total DBT Disbursed",
                    value=format_currency_value(summary['total_subsidy_disbursed'], currency_pref),
                    subtext="Bank Transfers Completed",
                    icon_name="check_circle",
                    bg_color="#ecfdf5",
                    border_accent="#10b981",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        with col7:
            st.markdown(
                render_kpi_card(
                    title="Approved Subsidies",
                    value=format_currency_value(summary['total_subsidy_approved'], currency_pref),
                    subtext="Passed Inspection Verification",
                    icon_name="shield",
                    bg_color="#f0fdfa",
                    border_accent="#0d9488",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        with col8:
            st.markdown(
                render_kpi_card(
                    title="Tracked Applications",
                    value=f"{summary['total_subsidy_applications']}",
                    subtext="Central Subsidy Ledger",
                    icon_name="users",
                    bg_color="#f8fafc",
                    border_accent="#64748b",
                    theme=current_theme,
                ),
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

    # 5. Visual Trends & Analytics (If enabled in settings)
    if settings.get("show_charts", True):
        chart_r1, chart_r2 = st.columns(2)

        with chart_r1:
            st.markdown("""
            <div class="saas-panel">
                <div class="saas-panel-header">
                    <span>Monthly Energy Balance & Flow (kWh)</span>
                    <span class="saas-badge badge-emerald">Generation vs Demand</span>
                </div>
            """, unsafe_allow_html=True)
            flow_data = pd.DataFrame({
                "Metric": ["Grid Import (kWh)", "Solar Export (kWh)", "Banked Surplus (kWh)"],
                "kWh": [float(summary["total_import_kwh"]), float(summary["total_export_kwh"]), float(summary["total_banked_kwh"])],
            })
            st.bar_chart(flow_data.set_index("Metric"), color="#059669", height=240)
            st.markdown("</div>", unsafe_allow_html=True)

        with chart_r2:
            st.markdown("""
            <div class="saas-panel">
                <div class="saas-panel-header">
                    <span>Consumer Tariff Category Distribution</span>
                    <span class="saas-badge badge-blue">Tariff Slabs</span>
                </div>
            """, unsafe_allow_html=True)
            cat_data = pd.DataFrame({
                "Category": ["Domestic (Slabs)", "Commercial (Flat)"],
                "Count": [summary["domestic_consumers"], summary["commercial_consumers"]],
            })
            st.bar_chart(cat_data.set_index("Category"), color="#0284c7", height=240)
            st.markdown("</div>", unsafe_allow_html=True)

    # 6. Recent Activity & Active Bank Ledgers (If enabled in settings)
    if settings.get("show_recent_activity", True):
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Active Consumer Bank Balances & Settlement Credit Ledgers</span>
                <span class="saas-badge badge-slate">Persistent Ledger</span>
            </div>
        """, unsafe_allow_html=True)

        state_p = DATA_DIR / "billing_state.json"
        if state_p.is_file():
            try:
                banks, credits, hist = load_state(state_p)
                all_cids = sorted(set(banks.keys()) | set(credits.keys()))
                ledger_display = []
                for cid in all_cids:
                    ledger_display.append({
                        "Consumer ID": cid,
                        "Bank Balance (kWh)": f"{banks.get(cid, ZERO):.2f}",
                        "Settlement Credit Balance": format_currency_value(credits.get(cid, ZERO), currency_pref),
                        "Accepted Export History (kWh)": ", ".join(f"{h:.1f}" for h in hist.get(cid, [])),
                    })
                st.dataframe(pd.DataFrame(ledger_display), use_container_width=True, hide_index=True)
            except Exception as e:
                st.info(f"State not available: {e}")
        st.markdown("</div>", unsafe_allow_html=True)


# ==============================================================================
# SECTION 2: CONSUMER MANAGEMENT
# ==============================================================================
elif menu == "Consumer Management":
    st.markdown(
        render_page_header(
            title="Consumer & Installation Management",
            subtitle="Searchable master directory, solar capacity compliance verification, and consumer onboarding.",
            badge_text="Consumer Registry",
            theme=current_theme,
        ),
        unsafe_allow_html=True,
    )

    try:
        consumers = validate_and_load_consumers(DATA_DIR / "consumers.csv")
        installations = validate_and_load_installations(DATA_DIR / "installations.csv", consumers)
    except Exception as e:
        st.error(f"Failed to load consumer data: {e}")
        st.stop()

    tab_c1, tab_c2 = st.tabs(["Master Directory & Profiles", "Register Consumer & Solar Plant"])

    with tab_c1:
        f1, f2 = st.columns([3, 1])
        with f1:
            sq = st.text_input("Filter directory", placeholder="Search by consumer ID or name...", label_visibility="collapsed")
        with f2:
            cat_pick = st.selectbox("Category", ["All Categories", "DOMESTIC", "COMMERCIAL"], label_visibility="collapsed")

        records = []
        for cid, c in consumers.items():
            inst = installations.get(cid)
            cap_val = inst.capacity_kwp if inst else ZERO
            load_val = c.sanctioned_load_kw

            compliance_status = "Compliant (Cap ≤ Load)" if cap_val <= load_val else "Forfeiture Active (Cap > Load)"

            records.append({
                "Consumer ID": c.consumer_id,
                "Name": c.name,
                "Category": c.category.value,
                "Sanctioned Load (kW)": f"{load_val:.2f}",
                "Plant ID": inst.plant_id if inst else "N/A",
                "Solar Capacity (kWp)": f"{cap_val:.2f}" if inst else "N/A",
                "Commissioning Date": format_date_value(inst.commissioning_date, date_format_pref) if inst else "N/A",
                "Compliance": compliance_status,
            })

        df_display = pd.DataFrame(records)
        if cat_pick != "All Categories":
            df_display = df_display[df_display["Category"] == cat_pick]
        if sq.strip():
            query = sq.strip().lower()
            df_display = df_display[
                df_display["Consumer ID"].str.lower().str.contains(query)
                | df_display["Name"].str.lower().str.contains(query)
            ]

        st.dataframe(df_display, use_container_width=True, hide_index=True)

        st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

        # Profile Inspector
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Consumer Profile & System Inspector</span>
                <span class="saas-badge badge-blue">System Specifications</span>
            </div>
        """, unsafe_allow_html=True)

        sel_cid = st.selectbox("Select Consumer for Profile Details", options=sorted(consumers.keys()))
        if sel_cid:
            sel_c = consumers[sel_cid]
            sel_inst = installations.get(sel_cid)

            b_val = ZERO
            c_val = ZERO
            state_p = DATA_DIR / "billing_state.json"
            if state_p.is_file():
                try:
                    banks, credits, _ = load_state(state_p)
                    b_val = banks.get(sel_cid, ZERO)
                    c_val = credits.get(sel_cid, ZERO)
                except Exception:
                    pass

            p1, p2, p3 = st.columns(3)
            with p1:
                st.markdown(f"""
                <div style="background: {'#16233b' if current_theme == 'dark' else '#f8fafc'}; border: 1px solid {'#263859' if current_theme == 'dark' else '#e2e8f0'}; border-radius: 9px; padding: 16px;">
                    <div style="font-size: 11px; font-weight: 700; text-transform: uppercase; color: #047857; margin-bottom: 8px;">Consumer Particulars</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>ID:</strong> {sel_c.consumer_id}</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Name:</strong> {sel_c.name}</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Tariff:</strong> {sel_c.category.value}</div>
                    <div style="font-size: 13.5px;"><strong>Sanctioned Load:</strong> {sel_c.sanctioned_load_kw} kW</div>
                </div>
                """, unsafe_allow_html=True)

            with p2:
                p_id_str = sel_inst.plant_id if sel_inst else "N/A"
                p_cap_str = f"{sel_inst.capacity_kwp} kWp" if sel_inst else "N/A"
                p_comm_str = format_date_value(sel_inst.commissioning_date, date_format_pref) if sel_inst else "N/A"
                p_ratio_str = f"{((sel_inst.capacity_kwp / sel_c.sanctioned_load_kw)*100):.1f}%" if sel_inst else "N/A"
                st.markdown(f"""
                <div style="background: {'#16233b' if current_theme == 'dark' else '#f8fafc'}; border: 1px solid {'#263859' if current_theme == 'dark' else '#e2e8f0'}; border-radius: 9px; padding: 16px;">
                    <div style="font-size: 11px; font-weight: 700; text-transform: uppercase; color: #0284c7; margin-bottom: 8px;">Solar Plant Specifications</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Plant ID:</strong> {p_id_str}</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Solar Capacity:</strong> {p_cap_str}</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Commissioned:</strong> {p_comm_str}</div>
                    <div style="font-size: 13.5px;"><strong>Capacity-to-Load Ratio:</strong> {p_ratio_str}</div>
                </div>
                """, unsafe_allow_html=True)

            with p3:
                eligibility_str = "Eligible (Domestic)" if sel_c.category == Category.DOMESTIC else "Ineligible (Commercial)"
                st.markdown(f"""
                <div style="background: {'#16233b' if current_theme == 'dark' else '#f8fafc'}; border: 1px solid {'#263859' if current_theme == 'dark' else '#e2e8f0'}; border-radius: 9px; padding: 16px;">
                    <div style="font-size: 11px; font-weight: 700; text-transform: uppercase; color: #b45309; margin-bottom: 8px;">Settlement Ledgers</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Active Bank:</strong> {b_val:.2f} kWh</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Credit Note:</strong> {format_currency_value(c_val, currency_pref)}</div>
                    <div style="font-size: 13.5px;"><strong>Subsidy:</strong> {eligibility_str}</div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("</div>", unsafe_allow_html=True)

    with tab_c2:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Register New Consumer & Grid-Tied Solar System</span>
                <span class="saas-badge badge-emerald">Onboarding Form</span>
            </div>
        """, unsafe_allow_html=True)

        with st.form("register_consumer_full_form"):
            fc1, fc2 = st.columns(2)
            with fc1:
                st.markdown("**Consumer Particulars**")
                next_cid = f"C{len(consumers)+1:03d}"
                f_cid = st.text_input("Consumer ID", value=next_cid).strip()
                f_name = st.text_input("Consumer Full Name", placeholder="e.g. Anand Sharma").strip()
                f_cat = st.selectbox("Tariff Category", ["DOMESTIC", "COMMERCIAL"])
                f_load = st.number_input("Sanctioned Load (kW)", min_value=0.5, max_value=1000.0, value=3.0, step=0.5)

            with fc2:
                st.markdown("**Solar Plant Specifications**")
                next_pid = f"P{len(installations)+1:03d}"
                f_pid = st.text_input("Solar Plant ID", value=next_pid).strip()
                f_cap = st.number_input("Installed Capacity (kWp)", min_value=0.5, max_value=1000.0, value=2.5, step=0.5)
                f_comm = st.date_input("Commissioning Date", value=date.today())

            st.caption("Note: Domestic systems automatically register a Central Solar Subsidy application (up to ₹78,000 maximum).")
            submit_consumer = st.form_submit_button("Register Consumer & Solar System", use_container_width=True)

            if submit_consumer:
                try:
                    c, inst = add_consumer_and_installation(
                        data_dir=DATA_DIR,
                        consumer_id=f_cid,
                        name=f_name,
                        category=f_cat,
                        sanctioned_load_kw=Decimal(str(f_load)),
                        plant_id=f_pid,
                        capacity_kwp=Decimal(str(f_cap)),
                        commissioning_date=f_comm,
                    )
                    st.success(f"Consumer '{c.consumer_id} - {c.name}' and Solar Plant '{inst.plant_id}' ({inst.capacity_kwp} kWp) registered successfully.")
                    st.rerun()
                except Exception as err:
                    st.error(f"Registration error: {err}")

        st.markdown("</div>", unsafe_allow_html=True)


# ==============================================================================
# SECTION 3: BILLING
# ==============================================================================
elif menu == "Billing & Settlement":
    st.markdown(
        render_page_header(
            title="Billing & Energy Banking Settlement",
            subtitle="Automated net-metering statement generation, progressive tariff slabs, late payment interest, and credit offsets.",
            badge_text="Net-Metering Engine",
            theme=current_theme,
        ),
        unsafe_allow_html=True,
    )

    bills_csv = DATA_DIR / "bills_output.csv"
    if not bills_csv.is_file():
        try:
            main.run(DATA_DIR)
        except Exception:
            pass

    df_bills = pd.read_csv(bills_csv) if bills_csv.is_file() else pd.DataFrame()

    tab_b1, tab_b2, tab_b3 = st.tabs([
        "Monthly Statements & Late Fee Calculator",
        "Generate Bills & Submit Readings",
        "Energy Bank & Credit Ledger",
    ])

    with tab_b1:
        if df_bills.empty:
            st.info("No billing statements generated yet. Run the settlement engine to generate statements.")
        else:
            bc1, bc2, bc3 = st.columns(3)
            with bc1:
                cons_opts = ["All Consumers"] + sorted(df_bills["consumer_id"].unique().tolist())
                sel_cons = st.selectbox("Consumer", cons_opts)
            with bc2:
                cycle_opts = ["All Cycles"] + sorted(df_bills.apply(lambda r: f"{r['year']}-{int(r['month']):02d}", axis=1).unique().tolist())
                sel_cycle = st.selectbox("Billing Cycle", cycle_opts)
            with bc3:
                stat_opts = ["All Statuses"] + sorted(df_bills["reading_status"].unique().tolist())
                sel_stat = st.selectbox("Status", stat_opts)

            filt_bills = df_bills.copy()
            if sel_cons != "All Consumers":
                filt_bills = filt_bills[filt_bills["consumer_id"] == sel_cons]
            if sel_cycle != "All Cycles":
                cy_yr, cy_mo = sel_cycle.split("-")
                filt_bills = filt_bills[(filt_bills["year"] == int(cy_yr)) & (filt_bills["month"] == int(cy_mo))]
            if sel_stat != "All Statuses":
                filt_bills = filt_bills[filt_bills["reading_status"] == sel_stat]

            st.markdown("""
            <div class="saas-panel">
                <div class="saas-panel-header">
                    <span>Settlement Financial Breakdown</span>
                    <span class="saas-badge badge-emerald">Certified Totals</span>
                </div>
            """, unsafe_allow_html=True)

            m1, m2, m3, m4, m5 = st.columns(5)
            with m1:
                st.metric("Energy Charges", format_currency_value(filt_bills['energy_charges'].sum(), currency_pref))
            with m2:
                st.metric("Fixed Charges", format_currency_value(filt_bills['fixed_charges'].sum(), currency_pref))
            with m3:
                st.metric("Electricity Duty", format_currency_value(filt_bills['electricity_duty'].sum(), currency_pref))
            with m4:
                st.metric("Credit Applied", format_currency_value(filt_bills['credit_applied'].sum(), currency_pref))
            with m5:
                st.metric("Net Total Payable", format_currency_value(filt_bills['net_payable'].sum(), currency_pref))

            disp_bills = filt_bills.copy()
            for col in ["energy_charges", "fixed_charges", "electricity_duty", "gross_amount", "credit_applied", "net_payable"]:
                if col in disp_bills.columns:
                    disp_bills[col] = disp_bills[col].apply(lambda x: format_currency_value(x, currency_pref))
            for col in ["net_units", "bank_opening_kwh", "bank_drawdown_kwh", "bank_added_kwh", "bank_closing_kwh", "forfeited_kwh", "net_billed_units"]:
                if col in disp_bills.columns:
                    disp_bills[col] = disp_bills[col].apply(lambda x: f"{float(x):.2f}")

            st.dataframe(disp_bills, use_container_width=True, hide_index=True)

            csv_buf = io.StringIO()
            filt_bills.to_csv(csv_buf, index=False)
            st.download_button(
                label="Download Filtered Statements (CSV)",
                data=csv_buf.getvalue(),
                file_name="bills_filtered.csv",
                mime="text/csv",
                use_container_width=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

            # Late Fee Calculator
            st.markdown("""
            <div class="saas-panel">
                <div class="saas-panel-header">
                    <span>Late Payment Interest & Surcharge Assessment</span>
                    <span class="saas-badge badge-amber">1.5% Monthly Interest</span>
                </div>
            """, unsafe_allow_html=True)

            late_c1, late_c2 = st.columns(2)
            with late_c1:
                bill_indices = filt_bills.index.tolist()
                chosen_idx = st.selectbox(
                    "Select Statement to Assess",
                    options=bill_indices,
                    format_func=lambda idx: f"Consumer {filt_bills.loc[idx, 'consumer_id']} ({filt_bills.loc[idx, 'year']}-{int(filt_bills.loc[idx, 'month']):02d}) — Net: {format_currency_value(filt_bills.loc[idx, 'net_payable'], currency_pref)}"
                )
                bill_row = filt_bills.loc[chosen_idx]
                default_b_date = date(int(bill_row["year"]), int(bill_row["month"]), 1)

                assess_b_date = st.date_input("Bill Generation Date", value=default_b_date, key="b_date_in")
                assess_p_date = st.date_input("Actual / Expected Payment Date", value=default_b_date + timedelta(days=25), key="p_date_in")

            with late_c2:
                late_res = calculate_bill_late_fee(
                    energy_charges=Decimal(str(bill_row["energy_charges"])),
                    fixed_charges=Decimal(str(bill_row["fixed_charges"])),
                    net_payable=Decimal(str(bill_row["net_payable"])),
                    bill_date=assess_b_date,
                    payment_date=assess_p_date,
                )

                st.markdown(f"""
                <div style="background: {'#16233b' if current_theme == 'dark' else '#f8fafc'}; border: 1px solid {'#263859' if current_theme == 'dark' else '#e2e8f0'}; border-radius: 9px; padding: 16px;">
                    <div style="font-size: 11px; font-weight: 700; text-transform: uppercase; margin-bottom: 8px;">Assessment Breakdown</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Due Date (15-Day Grace):</strong> {format_date_value(late_res['due_date'], date_format_pref)}</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Payment Date:</strong> {format_date_value(late_res['payment_date'], date_format_pref)}</div>
                    <div style="font-size: 13.5px; margin-bottom: 4px;"><strong>Overdue Days:</strong> {late_res['overdue_days']} day(s)</div>
                    <div style="font-size: 13.5px; margin-bottom: 6px;"><strong>Late Interest (1.5%/month):</strong> <span style="font-weight: 700; color: {'#dc2626' if late_res['late_fee'] > 0 else '#059669'};">{format_currency_value(late_res['late_fee'], currency_pref)}</span></div>
                    <hr style="border: 0; border-top: 1px dashed #cbd5e1; margin: 8px 0;">
                    <div style="font-size: 15px; font-weight: 700; color: #047857;">Adjusted Net Payable: {format_currency_value(late_res['adjusted_net_payable'], currency_pref)}</div>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("</div>", unsafe_allow_html=True)

    with tab_b2:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Record Monthly Meter Reading & Recalculate Bills</span>
                <span class="saas-badge badge-blue">Generation Submission</span>
            </div>
        """, unsafe_allow_html=True)

        try:
            consumers = validate_and_load_consumers(DATA_DIR / "consumers.csv")
            consumer_options = sorted(consumers.keys())
        except Exception:
            consumer_options = []

        with st.form("meter_reading_form_full"):
            r_c1, r_c2 = st.columns(2)
            with r_c1:
                read_cid = st.selectbox("Consumer ID", consumer_options)
                read_yr = st.number_input("Billing Year", min_value=2024, max_value=2030, value=2026)
                read_mo = st.selectbox("Billing Month", list(range(1, 13)), index=5, format_func=lambda m: f"Month {m}")

            with r_c2:
                read_imp = st.number_input("Grid Import (kWh)", min_value=0.0, max_value=100000.0, value=250.0, step=10.0)
                read_exp = st.number_input("Solar Export (kWh)", min_value=0.0, max_value=100000.0, value=120.0, step=10.0)

            st.caption("Submitting records reading, verifies 25% CUF limits, updates banking state, and regenerates statements.")
            reading_submit = st.form_submit_button("Submit Reading & Recalculate Bills", use_container_width=True)

            if reading_submit:
                try:
                    add_meter_reading_and_recompute(
                        data_dir=DATA_DIR,
                        consumer_id=read_cid,
                        year=read_yr,
                        month=read_mo,
                        import_kwh=Decimal(str(read_imp)),
                        export_kwh=Decimal(str(read_exp)),
                    )
                    st.success(f"Reading recorded for {read_cid} ({read_yr}-{read_mo:02d}) and bills recalculated successfully.")
                    st.rerun()
                except Exception as err:
                    st.error(f"Error: {err}")

        st.markdown("</div>", unsafe_allow_html=True)

    with tab_b3:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Consumer Energy Bank & Settlement Credit Balances</span>
                <span class="saas-badge badge-emerald">Persistent Storage</span>
            </div>
        """, unsafe_allow_html=True)

        state_path = DATA_DIR / "billing_state.json"
        if state_path.is_file():
            try:
                banks, credits, history = load_state(state_path)
                all_cids = sorted(set(banks.keys()) | set(credits.keys()))
                state_data = []
                for cid in all_cids:
                    c_obj = consumers.get(cid)
                    state_data.append({
                        "Consumer ID": cid,
                        "Consumer Name": c_obj.name if c_obj else "Unknown",
                        "Category": c_obj.category.value if c_obj else "Unknown",
                        "Active Bank Balance (kWh)": f"{banks.get(cid, ZERO):.2f}",
                        "Settlement Credit Balance": format_currency_value(credits.get(cid, ZERO), currency_pref),
                        "Accepted Export History (kWh)": ", ".join(f"{h:.1f}" for h in history.get(cid, [])),
                    })

                bk1, bk2 = st.columns(2)
                with bk1:
                    st.metric("Total Active Banked Surplus", f"{sum(banks.values(), ZERO):,.2f} kWh")
                with bk2:
                    st.metric("Total Outstanding Credit Notes", format_currency_value(sum(credits.values(), ZERO), currency_pref))

                st.dataframe(pd.DataFrame(state_data), use_container_width=True, hide_index=True)
            except Exception as e:
                st.error(f"Failed to load persistent billing state: {e}")
        else:
            st.info("No persistent billing state found. Execute the billing engine to initialize state.")

        st.markdown("</div>", unsafe_allow_html=True)


# ==============================================================================
# SECTION 4: SUBSIDY MANAGEMENT
# ==============================================================================
elif menu == "Subsidy Management":
    st.markdown(
        render_page_header(
            title="Solar Subsidy Lifecycle & DBT Management",
            subtitle="Central rooftop solar subsidy tracking, 90-day inspection deadline monitors, and 30-day DBT disbursement scheduling.",
            badge_text="Direct Benefit Transfer",
            theme=current_theme,
        ),
        unsafe_allow_html=True,
    )

    subsidy_manager = SubsidyManager(ledger_file=DATA_DIR / "subsidy_ledger.json")
    all_apps = subsidy_manager.get_all_applications()

    tab_s1, tab_s2, tab_s3, tab_s4 = st.tabs([
        "Subsidy Applications & Ledger",
        "90-Day Inspection Deadline Monitor",
        "Record Field Inspection Results",
        "Scheduled & Completed Disbursements",
    ])

    with tab_s1:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Central Subsidy Applications Ledger</span>
                <span class="saas-badge badge-blue">MNRE Scheme</span>
            </div>
        """, unsafe_allow_html=True)

        if not all_apps:
            st.info("No subsidy applications registered in the persistent ledger.")
        else:
            sub_status_filter = st.selectbox("Filter Applications by Lifecycle Status", ["All Statuses"] + [s.value for s in SubsidyStatus])

            apps_rows = []
            for app in all_apps:
                if sub_status_filter != "All Statuses" and app.status.value != sub_status_filter:
                    continue
                apps_rows.append({
                    "Application ID": app.application_id,
                    "Consumer ID": app.consumer_id,
                    "Plant ID": app.plant_id,
                    "Category": app.category.value,
                    "Capacity (kWp)": f"{app.capacity_kwp:.2f}",
                    "Commissioning Date": format_date_value(app.commissioning_date, date_format_pref),
                    "Inspection Deadline": format_date_value(app.inspection_deadline, date_format_pref) if app.inspection_deadline else "N/A",
                    "Status": app.status.value,
                    "Base Subsidy": format_currency_value(app.base_subsidy_amount, currency_pref),
                    "Approved Subsidy": format_currency_value(app.approved_subsidy_amount, currency_pref),
                    "Inspection Date": format_date_value(app.inspection_date, date_format_pref) if app.inspection_date else "Pending",
                    "Disbursement Date": format_date_value(app.disbursement_date, date_format_pref) if app.disbursement_date else "N/A",
                    "Remarks": app.remarks,
                })
            st.dataframe(pd.DataFrame(apps_rows), use_container_width=True, hide_index=True)

        st.markdown("</div>", unsafe_allow_html=True)

    with tab_s2:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>90-Day Inspection Deadline Monitor</span>
                <span class="saas-badge badge-amber">Regulatory Window</span>
            </div>
        """, unsafe_allow_html=True)

        as_of_deadline = st.date_input("Evaluation Reference Date", value=date.today(), key="as_of_deadline_in")
        tracker_data = get_inspection_deadline_tracker(DATA_DIR, as_of_date=as_of_deadline)

        if not tracker_data:
            st.info("No applications to monitor.")
        else:
            df_track = pd.DataFrame(tracker_data)
            pending_track = df_track[df_track["status"] == SubsidyStatus.PENDING_INSPECTION.value]

            d1, d2, d3 = st.columns(3)
            with d1:
                st.metric("Pending Inspection", len(pending_track))
            with d2:
                exp_soon_count = len(pending_track[pending_track["deadline_status"] == "EXPIRING_SOON"])
                st.metric("Expiring Soon (≤ 15 Days)", exp_soon_count)
            with d3:
                overdue_count = len(pending_track[pending_track["deadline_status"] == "OVERDUE"])
                st.metric("Overdue (> 90 Days)", overdue_count)

            st.dataframe(df_track, use_container_width=True, hide_index=True)

            if st.button("Check & Lapsed Overdue Deadlines", use_container_width=True):
                lapsed = subsidy_manager.check_deadlines(as_of_deadline)
                subsidy_manager.save_ledger()
                subsidy_manager.export_report_csv(DATA_DIR / "subsidy_report.csv")
                if lapsed:
                    st.warning(f"Marked {len(lapsed)} overdue application(s) as LAPSED: {', '.join(a.application_id for a in lapsed)}")
                else:
                    st.success("No applications currently exceed their 90-day inspection deadline.")
                st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    with tab_s3:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Record Site Inspection Certification</span>
                <span class="saas-badge badge-emerald">Field Inspection</span>
            </div>
        """, unsafe_allow_html=True)

        pending_for_insp = [a for a in all_apps if a.status == SubsidyStatus.PENDING_INSPECTION]
        if not pending_for_insp:
            st.info("No applications currently awaiting site inspection.")
        else:
            with st.form("record_inspection_form"):
                insp_app_id = st.selectbox(
                    "Target Subsidy Application",
                    options=[a.application_id for a in pending_for_insp],
                    format_func=lambda aid: f"{aid} (Consumer: {subsidy_manager.get_application(aid).consumer_id}, Plant: {subsidy_manager.get_application(aid).capacity_kwp} kWp)"
                )
                target_app = subsidy_manager.get_application(insp_app_id)

                ic1, ic2 = st.columns(2)
                with ic1:
                    insp_d = st.date_input("Inspection Date", value=date.today())
                    insp_pass = st.selectbox("Certification Outcome", ["PASS", "FAIL"]) == "PASS"

                with ic2:
                    insp_refile = st.checkbox("Refiled Inspection (applies 10% penalty reduction)", value=False)
                    insp_rem = st.text_input("Inspector Verification Remarks", value="Physical installation verified and approved")

                submit_insp_btn = st.form_submit_button("Record Inspection & Schedule Disbursement", use_container_width=True)
                if submit_insp_btn:
                    try:
                        updated_app = record_dashboard_inspection(
                            data_dir=DATA_DIR,
                            identifier=insp_app_id,
                            inspection_date=insp_d,
                            passed=insp_pass,
                            is_refiled=insp_refile,
                            remarks=insp_rem,
                        )
                        st.success(
                            f"Inspection recorded for {updated_app.application_id}! "
                            f"Status: {updated_app.status.value}. Approved Subsidy: {format_currency_value(updated_app.approved_subsidy_amount, currency_pref)}. "
                            f"Disbursement Date: {format_date_value(updated_app.disbursement_date, date_format_pref)}"
                        )
                        st.rerun()
                    except Exception as err:
                        st.error(f"Error recording inspection: {err}")

        st.markdown("</div>", unsafe_allow_html=True)

    with tab_s4:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Scheduled and Completed DBT Disbursements</span>
                <span class="saas-badge badge-emerald">DBT Transfers</span>
            </div>
        """, unsafe_allow_html=True)

        as_of_disb = st.date_input("Disbursement Evaluation Date", value=date.today(), key="as_of_disb_in")
        disb_data = get_disbursement_tracker(DATA_DIR, as_of_date=as_of_disb)

        d_sub1, d_sub2 = st.tabs(["Scheduled Payouts (Waiting 30-Day Delay)", "Completed Disbursements"])

        with d_sub1:
            scheduled_items = disb_data["scheduled"]
            if not scheduled_items:
                st.info("No applications are currently awaiting scheduled disbursement.")
            else:
                st.dataframe(pd.DataFrame(scheduled_items), use_container_width=True, hide_index=True)

                if st.button("Execute Due DBT Disbursements", use_container_width=True):
                    disbursed = subsidy_manager.process_disbursements(as_of_disb)
                    subsidy_manager.save_ledger()
                    subsidy_manager.export_report_csv(DATA_DIR / "subsidy_report.csv")
                    if disbursed:
                        st.success(f"Executed {len(disbursed)} disbursement(s): {', '.join(a.application_id for a in disbursed)}")
                    else:
                        st.info("No disbursements are due as of this evaluation date.")
                    st.rerun()

        with d_sub2:
            completed_items = disb_data["completed"]
            if not completed_items:
                st.info("No completed disbursements recorded yet.")
            else:
                tot_disb_amt = sum((Decimal(str(item["disbursed_amount"])) for item in completed_items), ZERO)
                st.metric("Total Completed DBT Disbursements", format_currency_value(tot_disb_amt, currency_pref))
                st.dataframe(pd.DataFrame(completed_items), use_container_width=True, hide_index=True)

        st.markdown("</div>", unsafe_allow_html=True)


# ==============================================================================
# SECTION 5: REPORTS & ANALYTICS
# ==============================================================================
elif menu == "Reports & Analytics":
    st.markdown(
        render_page_header(
            title="Reports & Settlement Analytics",
            subtitle="Certified data exports, aggregated monthly trends, and tariff regulations reference.",
            badge_text="Executive Reports",
            theme=current_theme,
        ),
        unsafe_allow_html=True,
    )

    tab_r1, tab_r2, tab_r3 = st.tabs([
        "Data Export Hub",
        "Monthly Settlement Trends",
        "Regulatory Reference & Tariffs",
    ])

    with tab_r1:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Download Settlement & Subsidy CSV Files</span>
                <span class="saas-badge badge-blue">Official Outputs</span>
            </div>
        """, unsafe_allow_html=True)

        exp_col1, exp_col2 = st.columns(2)

        with exp_col1:
            st.markdown("##### Monthly Net-Metering Bills (`bills_output.csv`)")
            bills_file = DATA_DIR / "bills_output.csv"
            if bills_file.is_file():
                df_b_view = pd.read_csv(bills_file)
                st.write(f"**Records:** {len(df_b_view)} statement rows")
                with bills_file.open("rb") as f:
                    st.download_button(
                        label="Download bills_output.csv",
                        data=f.read(),
                        file_name="bills_output.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                st.dataframe(df_b_view.head(5), use_container_width=True, hide_index=True)
            else:
                st.info("bills_output.csv not found.")

        with exp_col2:
            st.markdown("##### Subsidy Settlement Report (`subsidy_report.csv`)")
            sub_file = DATA_DIR / "subsidy_report.csv"
            if sub_file.is_file():
                df_s_view = pd.read_csv(sub_file)
                st.write(f"**Records:** {len(df_s_view)} application rows")
                with sub_file.open("rb") as f:
                    st.download_button(
                        label="Download subsidy_report.csv",
                        data=f.read(),
                        file_name="subsidy_report.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                st.dataframe(df_s_view.head(5), use_container_width=True, hide_index=True)
            else:
                st.info("subsidy_report.csv not found.")

        st.markdown("</div>", unsafe_allow_html=True)

    with tab_r2:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Monthly Aggregated Settlement Summaries</span>
                <span class="saas-badge badge-emerald">Financial Aggregations</span>
            </div>
        """, unsafe_allow_html=True)

        monthly_rows = get_monthly_billing_summary(DATA_DIR)
        if not monthly_rows:
            st.info("No monthly summaries available. Run the billing cycle to generate data.")
        else:
            df_mo = pd.DataFrame(monthly_rows)

            disp_mo = df_mo.copy()
            for col in ["energy_charges", "fixed_charges", "electricity_duty", "gross_amount", "credit_applied", "net_payable"]:
                if col in disp_mo.columns:
                    disp_mo[col] = disp_mo[col].apply(lambda x: format_currency_value(x, currency_pref))
            for col in ["net_units", "bank_drawdown_kwh", "bank_added_kwh", "bank_closing_kwh", "forfeited_kwh", "net_billed_units"]:
                if col in disp_mo.columns:
                    disp_mo[col] = disp_mo[col].apply(lambda x: f"{float(x):.2f}")

            st.dataframe(disp_mo, use_container_width=True, hide_index=True)

            csv_mo_buf = io.StringIO()
            df_mo.to_csv(csv_mo_buf, index=False)
            st.download_button(
                label="Download Monthly Summary (CSV)",
                data=csv_mo_buf.getvalue(),
                file_name="monthly_billing_summary.csv",
                mime="text/csv",
                use_container_width=True,
            )

            st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

            t1, t2 = st.columns(2)
            with t1:
                st.markdown("**Monthly Energy Surplus Added vs Bank Drawdown (kWh)**")
                chart_e = df_mo[["cycle", "bank_added_kwh", "bank_drawdown_kwh"]].copy()
                chart_e["bank_added_kwh"] = chart_e["bank_added_kwh"].astype(float)
                chart_e["bank_drawdown_kwh"] = chart_e["bank_drawdown_kwh"].astype(float)
                chart_e = chart_e.rename(columns={"bank_added_kwh": "Surplus Added (kWh)", "bank_drawdown_kwh": "Bank Drawn (kWh)"})
                st.bar_chart(chart_e.set_index("cycle"), color=["#059669", "#d97706"], height=240)

            with t2:
                st.markdown("**Monthly Revenue Composition (₹)**")
                chart_r = df_mo[["cycle", "energy_charges", "fixed_charges", "net_payable"]].copy()
                chart_r["energy_charges"] = chart_r["energy_charges"].astype(float)
                chart_r["fixed_charges"] = chart_r["fixed_charges"].astype(float)
                chart_r["net_payable"] = chart_r["net_payable"].astype(float)
                chart_r = chart_r.rename(columns={"energy_charges": "Energy", "fixed_charges": "Fixed", "net_payable": "Net Payable"})
                st.line_chart(chart_r.set_index("cycle"), color=["#059669", "#0284c7", "#8b5cf6"], height=240)

        st.markdown("</div>", unsafe_allow_html=True)

    with tab_r3:
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Regulatory Tariffs & Central Subsidy Guidelines</span>
                <span class="saas-badge badge-slate">Policy Architecture</span>
            </div>
        """, unsafe_allow_html=True)

        reg1, reg2 = st.columns(2)
        with reg1:
            st.markdown(f"""
            <div style="background: {'#16233b' if current_theme == 'dark' else '#f8fafc'}; border: 1px solid {'#263859' if current_theme == 'dark' else '#e2e8f0'}; border-radius: 9px; padding: 18px;">
                <div style="font-size: 13px; font-weight: 700; color: #047857; margin-bottom: 10px;">Domestic Category Tariffs (Progressive Slabs)</div>
                <div style="font-size: 13px; line-height: 1.6;">
                    • <strong>0 – 100 units:</strong> ₹4.00 / kWh<br>
                    • <strong>101 – 200 units:</strong> ₹5.50 / kWh<br>
                    • <strong>201 – 300 units:</strong> ₹7.00 / kWh<br>
                    • <strong>Above 300 units:</strong> ₹8.00 / kWh<br>
                    • <strong>Fixed Charges:</strong> ₹50.00 / kW / month on max(sanctioned load, capacity)<br>
                    • <strong>Electricity Duty:</strong> 9.0% on net energy charges<br>
                    • <strong>March Annual Settlement:</strong> ₹3.00 / kWh credited to consumer account<br>
                    • <strong>Late Interest:</strong> 1.5% monthly after 15-day grace period
                </div>
            </div>
            """, unsafe_allow_html=True)

        with reg2:
            st.markdown(f"""
            <div style="background: {'#16233b' if current_theme == 'dark' else '#f8fafc'}; border: 1px solid {'#263859' if current_theme == 'dark' else '#e2e8f0'}; border-radius: 9px; padding: 18px;">
                <div style="font-size: 13px; font-weight: 700; color: #0284c7; margin-bottom: 10px;">Commercial Category & Central Subsidy Slabs</div>
                <div style="font-size: 13px; line-height: 1.6;">
                    • <strong>Commercial Energy Charge:</strong> Flat ₹9.00 / kWh<br>
                    • <strong>Commercial Fixed Charges:</strong> ₹150.00 / kW / month on max(load, capacity)<br>
                    • <strong>Commercial Electricity Duty:</strong> 6.0% on net energy charges<br>
                    • <strong>Commercial Subsidy:</strong> Ineligible (₹0.00)<br>
                    <hr style="border: 0; border-top: 1px dashed #cbd5e1; margin: 8px 0;">
                    • <strong>Subsidy Slab 1 (≤ 2.0 kWp):</strong> ₹30,000 / kWp<br>
                    • <strong>Subsidy Slab 2 (2.0 – 3.0 kWp):</strong> ₹60,000 + (Capacity - 2) × ₹18,000<br>
                    • <strong>Subsidy Cap (> 3.0 kWp):</strong> Fixed maximum ₹78,000.00<br>
                    • <strong>Inspection Window:</strong> Mandatory 90 days from commissioning
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("</div>", unsafe_allow_html=True)


# ==============================================================================
# SECTION 6: SETTINGS
# ==============================================================================
elif menu == "Settings":
    st.markdown(
        render_page_header(
            title="System Preferences & Configuration",
            subtitle="Manage appearance, dashboard visibility, regional formatting, and persistent state controls.",
            badge_text="Persistent Configuration",
            theme=current_theme,
        ),
        unsafe_allow_html=True,
    )

    with st.form("user_preferences_form"):
        # Section A: Appearance
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Appearance & Theme</span>
                <span class="saas-badge badge-emerald">Visual Display</span>
            </div>
        """, unsafe_allow_html=True)

        app_c1, app_c2 = st.columns(2)
        with app_c1:
            theme_choice = st.selectbox(
                "Interface Theme",
                ["light", "dark"],
                index=0 if current_theme == "light" else 1,
                format_func=lambda t: "☀️ Light Mode (Clean Off-White)" if t == "light" else "🌙 Dark Mode (Executive Navy)",
            )
        with app_c2:
            density_choice = st.selectbox(
                "Layout Density",
                ["comfortable", "compact"],
                index=0 if layout_density == "comfortable" else 1,
                format_func=lambda d: "Comfortable (Standard spacing)" if d == "comfortable" else "Compact (Dense data view)",
            )

        sidebar_pref_choice = st.selectbox(
            "Sidebar Navigation State",
            ["expanded", "collapsed"],
            index=0 if not settings.get("sidebar_collapsed", False) else 1,
            format_func=lambda s: "Expanded (Show all labels and status)" if s == "expanded" else "Collapsed (Compact mode)",
        )

        st.markdown("</div>", unsafe_allow_html=True)

        # Section B: Dashboard Preferences
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Dashboard Display Preferences</span>
                <span class="saas-badge badge-blue">Widgets & Layout</span>
            </div>
        """, unsafe_allow_html=True)

        db_c1, db_c2 = st.columns(2)
        with db_c1:
            show_kpi = st.checkbox("Display Executive KPI Cards", value=settings.get("show_kpi_cards", True))
            show_charts_pref = st.checkbox("Display Analytics Charts", value=settings.get("show_charts", True))

        with db_c2:
            show_act_pref = st.checkbox("Display Consumer Bank Balances Table", value=settings.get("show_recent_activity", True))
            show_notifs_pref = st.checkbox("Display Notification Alerts Center", value=settings.get("show_notifications", True))

        landing_opts = ["Dashboard", "Consumer Management", "Billing & Settlement", "Subsidy Management", "Reports & Analytics"]
        cur_landing = settings.get("default_landing_page", "Dashboard")
        landing_idx = landing_opts.index(cur_landing) if cur_landing in landing_opts else 0
        default_landing = st.selectbox("Default Landing Page upon App Launch", landing_opts, index=landing_idx)

        st.markdown("</div>", unsafe_allow_html=True)

        # Section C: Regional Preferences
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Regional Formatting & Units</span>
                <span class="saas-badge badge-amber">Localization</span>
            </div>
        """, unsafe_allow_html=True)

        reg_c1, reg_c2 = st.columns(2)
        with reg_c1:
            currency_choice = st.selectbox("Currency Display", ["INR"], format_func=lambda c: "Indian Rupee (₹ INR)")
        with reg_c2:
            date_fmt_choice = st.selectbox(
                "Date Display Format",
                ["YYYY-MM-DD", "DD-MM-YYYY"],
                index=0 if date_format_pref == "YYYY-MM-DD" else 1,
            )

        st.markdown("</div>", unsafe_allow_html=True)

        # Section D: Data Management & Persistence
        st.markdown("""
        <div class="saas-panel">
            <div class="saas-panel-header">
                <span>Data Management & State Synchronization</span>
                <span class="saas-badge badge-slate">Data Sync</span>
            </div>
        """, unsafe_allow_html=True)

        last_sync = settings.get("last_updated") or "Never"
        st.caption(f"Last Configuration Synchronization: **{last_sync}**")

        save_btn = st.form_submit_button("Save All Preferences", use_container_width=True)
        if save_btn:
            new_settings = {
                "theme": theme_choice,
                "layout_density": density_choice,
                "sidebar_collapsed": sidebar_pref_choice == "collapsed",
                "show_kpi_cards": show_kpi,
                "show_charts": show_charts_pref,
                "show_recent_activity": show_act_pref,
                "show_notifications": show_notifs_pref,
                "default_landing_page": default_landing,
                "currency_symbol": currency_choice,
                "date_format": date_fmt_choice,
            }
            st.session_state.user_settings.update(new_settings)
            save_user_settings(SETTINGS_FILE, st.session_state.user_settings)
            st.success("Preferences saved successfully.")
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    # Export User Configuration JSON
    st.markdown("##### Export Current Configuration")
    cfg_json = json.dumps(settings, indent=2)
    st.download_button(
        label="Download user_settings.json",
        data=cfg_json,
        file_name="user_settings.json",
        mime="application/json",
        use_container_width=True,
    )
