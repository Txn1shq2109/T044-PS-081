from ps081.ui_components import (
    render_sidebar_brand,
    render_sidebar_system_status,
    render_page_header,
    render_kpi_card,
    render_status_pill,
    render_drawer_script,
    get_theme_css,
    CUSTOM_CSS,
)


def test_ui_components_render_valid_html():
    # Brand: positional, keyword, default, and kwargs compatibility
    brand_default = render_sidebar_brand()
    assert "SolarSettle" in brand_default
    assert "#0f172a" in brand_default

    brand_html_light = render_sidebar_brand(theme="light")
    assert "SolarSettle" in brand_html_light
    assert "#0f172a" in brand_html_light  # Dark text in light mode

    brand_html_dark = render_sidebar_brand(theme="dark", extra_arg="ignored")
    assert "SolarSettle" in brand_html_dark
    assert "#ffffff" in brand_html_dark  # White text in dark mode

    # Slide-out drawer script
    drawer_html = render_drawer_script("light")
    assert "stSidebarCollapseButton" in drawer_html
    assert "parentDoc" in drawer_html

    # System status (Light & Dark)
    status_html_light = render_sidebar_system_status(5, 12, "light")
    assert "ONLINE" in status_html_light
    assert "Registered Consumers" in status_html_light
    assert "#0f172a" in status_html_light  # High contrast text in light mode

    status_html_dark = render_sidebar_system_status(5, 12, "dark")
    assert "ONLINE" in status_html_dark
    assert "#f8fafc" in status_html_dark  # High contrast text in dark mode

    # Page header
    header_html = render_page_header("Billing Overview", "Manage invoices", "Live")
    assert "Billing Overview" in header_html
    assert "Manage invoices" in header_html
    assert "Live" in header_html

    # KPI card
    kpi_html = render_kpi_card("Total Export", "450 kWh", "vs 200 kWh Import", "zap")
    assert "Total Export" in kpi_html
    assert "450 kWh" in kpi_html

    # Status pill
    pill_ok = render_status_pill("ACCEPTED")
    assert "badge-emerald" in pill_ok
    pill_warn = render_status_pill("OVERDUE")
    assert "badge-rose" in pill_warn

    # CSS & Full Width Tests
    css_light = get_theme_css("light")
    assert "#0f172a" in css_light
    assert "#ffffff" in css_light
    assert "max-width: 100% !important;" in css_light
    assert "width: 100% !important;" in css_light
    assert "stExpandSidebarButton" in css_light
    assert "stSidebarCollapseButton" in css_light
    assert "Plus Jakarta Sans" in css_light

    css_dark = get_theme_css("dark")
    assert "#0b1220" in css_dark  # Sidebar bg in dark mode
    assert "#f8fafc" in css_dark  # Sidebar text in dark mode
    assert "#064e3b" in css_dark  # Active nav item bg in dark mode
    assert "max-width: 100% !important;" in css_dark
    assert "stExpandSidebarButton" in css_dark

    assert "Plus Jakarta Sans" in CUSTOM_CSS
    assert "stSidebar" in CUSTOM_CSS
