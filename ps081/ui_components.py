"""
SolarSettle Enterprise Design System & UI Components.
Provides responsive full-width layout, dual-mode theme switching (Light / Dark),
and high-contrast sidebar styling for enterprise clarity.
"""

from typing import Any

# SVG Icons
SVG_ICONS = {
    "users": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#059669" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M22 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path></svg>""",
    "zap": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>""",
    "sun": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line></svg>""",
    "battery": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#059669" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="1" y="6" width="18" height="12" rx="2" ry="2"></rect><line x1="23" y1="13" x2="23" y2="11"></line><line x1="6" y1="10" x2="6" y2="14"></line><line x1="10" y1="10" x2="10" y2="14"></line><line x1="14" y1="10" x2="14" y2="14"></line></svg>""",
    "shield": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg>""",
    "check_circle": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>""",
    "clock": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#f59e0b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>""",
    "arrow_flow": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#8b5cf6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="17 1 21 5 17 9"></polyline><path d="M3 11V9a4 4 0 0 1 4-4h14"></path><polyline points="7 23 3 19 7 15"></polyline><path d="M21 13v2a4 4 0 0 1-4 4H3"></path></svg>""",
    "alert_triangle": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#e11d48" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>""",
    "search": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#64748b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>""",
    "settings": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#64748b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>""",
}


def get_theme_css(theme: str = "light", layout_density: str = "comfortable", *args: Any, **kwargs: Any) -> str:
    """Generate dynamic CSS adapting to Light or Dark mode with full viewport width and high-contrast sidebar."""
    resolved_theme = kwargs.get("theme", theme)
    is_dark = resolved_theme == "dark"
    resolved_density = kwargs.get("layout_density", layout_density)
    is_compact = resolved_density == "compact"

    # Color tokens for Main Area
    app_bg = "#070b14" if is_dark else "#f8fafc"
    card_bg = "#0f172a" if is_dark else "#ffffff"
    card_border = "#1e293b" if is_dark else "#e2e8f0"
    text_primary = "#f8fafc" if is_dark else "#0f172a"
    text_secondary = "#94a3b8" if is_dark else "#475569"
    panel_bg = "#0f172a" if is_dark else "#ffffff"
    input_bg = "#111c33" if is_dark else "#ffffff"
    input_border = "#1e293b" if is_dark else "#cbd5e1"
    subtle_bg = "#16233b" if is_dark else "#f1f5f9"

    # Sidebar Specific High-Contrast Tokens
    if is_dark:
        sidebar_bg = "#0b1220"
        sidebar_border = "#1e2c47"
        sidebar_text = "#f8fafc"
        sidebar_secondary = "#cbd5e1"
        sidebar_hover_bg = "#1e293b"
        sidebar_hover_text = "#ffffff"
        sidebar_active_bg = "#064e3b"
        sidebar_active_text = "#ffffff"
        sidebar_active_border = "#10b981"
        sidebar_btn_bg = "#111a2e"
        sidebar_btn_text = "#f8fafc"
        sidebar_btn_border = "#1e2c47"
        hamburger_bg = "#0f172a"
        hamburger_border = "#1e293b"
        hamburger_color = "#f8fafc"
        hamburger_hover_bg = "#1e293b"
        close_btn_color = "#cbd5e1"
        close_btn_hover_bg = "#1e293b"
        backdrop_bg = "rgba(11, 18, 32, 0.65)"
    else:
        sidebar_bg = "#ffffff"
        sidebar_border = "#e2e8f0"
        sidebar_text = "#0f172a"
        sidebar_secondary = "#475569"
        sidebar_hover_bg = "#f1f5f9"
        sidebar_hover_text = "#0f172a"
        sidebar_active_bg = "#ecfdf5"
        sidebar_active_text = "#047857"
        sidebar_active_border = "#059669"
        sidebar_btn_bg = "#ffffff"
        sidebar_btn_text = "#0f172a"
        sidebar_btn_border = "#cbd5e1"
        hamburger_bg = "#ffffff"
        hamburger_border = "#cbd5e1"
        hamburger_color = "#0f172a"
        hamburger_hover_bg = "#f1f5f9"
        close_btn_color = "#64748b"
        close_btn_hover_bg = "#f1f5f9"
        backdrop_bg = "rgba(15, 23, 42, 0.35)"

    block_padding_top = "1rem" if is_compact else "1.5rem"
    block_padding_bottom = "1.5rem" if is_compact else "2.5rem"

    return f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

    :root {{
        --font-sans: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        --font-mono: 'JetBrains Mono', monospace;
    }}

    html, body, [class*="css"] {{
        font-family: var(--font-sans);
        color: {text_primary};
    }}

    /* -------------------------------------------------------------------------
       1. FULL SCREEN LAYOUT: 100% Viewport Width Without Distortion
       ------------------------------------------------------------------------- */
    .stApp {{
        background-color: {app_bg} !important;
        color: {text_primary} !important;
        width: 100% !important;
    }}

    /* Keep main container 100% full width and prevent shrinkage on drawer open */
    div[data-testid="stAppViewContainer"] > section.main,
    section.main {{
        margin-left: 0 !important;
        width: 100% !important;
        max-width: 100% !important;
        padding-left: 0 !important;
    }}

    .block-container {{
        padding-top: {block_padding_top} !important;
        padding-bottom: {block_padding_bottom} !important;
        padding-left: 5rem !important; /* Space for the 42x42px hamburger button */
        padding-right: 1.75rem !important;
        max-width: 100% !important;
        width: 100% !important;
    }}

    div[data-testid="stAppViewBlockContainer"] {{
        width: 100% !important;
        max-width: 100% !important;
    }}

    #MainMenu, footer {{ visibility: hidden; }}
    
    header[data-testid="stHeader"] {{
        background: transparent !important;
        height: 3.75rem !important;
        z-index: 1000001 !important;
    }}

    [data-testid="stHeader"] [data-testid="stToolbar"],
    [data-testid="stHeader"] button,
    [data-testid="stSidebarCollapseButton"],
    button[data-testid="stExpandSidebarButton"] {{
        pointer-events: auto !important;
    }}

    /* -------------------------------------------------------------------------
       2. FIXED TOP-LEFT HAMBURGER MENU BUTTON (☰) - 42x42px Clickable Area
       ------------------------------------------------------------------------- */
    button[data-testid="stExpandSidebarButton"],
    [data-testid="stToolbar"] [data-testid="stExpandSidebarButton"],
    [data-testid="stHeader"] button[aria-label="Expand sidebar"],
    button[aria-label="Expand sidebar"],
    div:not(section[data-testid="stSidebar"]) [data-testid="stSidebarCollapseButton"] button,
    .solarse-hamburger-btn {{
        position: fixed !important;
        top: 14px !important;
        left: 16px !important;
        width: 42px !important;
        height: 42px !important;
        min-width: 42px !important;
        min-height: 42px !important;
        border-radius: 9px !important;
        background-color: {hamburger_bg} !important;
        border: 1px solid {hamburger_border} !important;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.15) !important;
        z-index: 1000005 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        visibility: visible !important;
        opacity: 1 !important;
        pointer-events: auto !important;
        transition: all 0.18s ease-in-out !important;
    }}

    button[data-testid="stExpandSidebarButton"]:hover,
    [data-testid="stToolbar"] [data-testid="stExpandSidebarButton"]:hover,
    [data-testid="stHeader"] button[aria-label="Expand sidebar"]:hover,
    button[aria-label="Expand sidebar"]:hover,
    div:not(section[data-testid="stSidebar"]) [data-testid="stSidebarCollapseButton"] button:hover,
    .solarse-hamburger-btn:hover {{
        background-color: {hamburger_hover_bg} !important;
        border-color: #10b981 !important;
        box-shadow: 0 0 12px rgba(16, 185, 129, 0.4) !important;
        transform: scale(1.05) !important;
    }}

    /* Replace default arrow with crisp 3-line hamburger menu icon (☰) */
    button[data-testid="stExpandSidebarButton"] > span,
    button[data-testid="stExpandSidebarButton"] svg,
    [data-testid="stHeader"] button[aria-label="Expand sidebar"] > span,
    [data-testid="stHeader"] button[aria-label="Expand sidebar"] svg,
    div:not(section[data-testid="stSidebar"]) [data-testid="stSidebarCollapseButton"] button > span,
    div:not(section[data-testid="stSidebar"]) [data-testid="stSidebarCollapseButton"] button svg {{
        display: none !important;
    }}

    button[data-testid="stExpandSidebarButton"]::before,
    [data-testid="stHeader"] button[aria-label="Expand sidebar"]::before,
    button[aria-label="Expand sidebar"]::before,
    div:not(section[data-testid="stSidebar"]) [data-testid="stSidebarCollapseButton"] button::before {{
        content: "" !important;
        display: block !important;
        width: 18px !important;
        height: 14px !important;
        background: linear-gradient(
            to bottom,
            {hamburger_color} 0%, {hamburger_color} 16.6%,
            transparent 16.6%, transparent 41.6%,
            {hamburger_color} 41.6%, {hamburger_color} 58.3%,
            transparent 58.3%, transparent 83.3%,
            {hamburger_color} 83.3%, {hamburger_color} 100%
        ) !important;
        border-radius: 1px !important;
    }}

    /* -------------------------------------------------------------------------
       3. SUBTLE CLOSE ICON (✕) INSIDE DRAWER HEADER
       ------------------------------------------------------------------------- */
    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] {{
        position: absolute !important;
        top: 14px !important;
        right: 12px !important;
        z-index: 1000006 !important;
        display: flex !important;
        visibility: visible !important;
    }}

    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button,
    section[data-testid="stSidebar"] button[aria-label="Collapse sidebar"] {{
        width: 32px !important;
        height: 32px !important;
        border-radius: 7px !important;
        background: transparent !important;
        border: 1px solid transparent !important;
        color: {close_btn_color} !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        transition: all 0.15s ease !important;
    }}

    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button:hover,
    section[data-testid="stSidebar"] button[aria-label="Collapse sidebar"]:hover {{
        background-color: {close_btn_hover_bg} !important;
        color: #ef4444 !important;
        border-color: rgba(239, 68, 68, 0.25) !important;
    }}

    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button > span,
    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button svg,
    section[data-testid="stSidebar"] button[aria-label="Collapse sidebar"] > span,
    section[data-testid="stSidebar"] button[aria-label="Collapse sidebar"] svg {{
        display: none !important;
    }}

    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button::before,
    section[data-testid="stSidebar"] button[aria-label="Collapse sidebar"]::before {{
        content: "✕" !important;
        font-size: 16px !important;
        font-weight: 700 !important;
        line-height: 1 !important;
        color: {close_btn_color} !important;
    }}

    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button:hover::before,
    section[data-testid="stSidebar"] button[aria-label="Collapse sidebar"]:hover::before {{
        color: #ef4444 !important;
    }}

    /* -------------------------------------------------------------------------
       4. 300PX SLIDE-OUT OVERLAY DRAWER & FULL SCREEN DASHBOARD
       ------------------------------------------------------------------------- */
    section[data-testid="stSidebar"] {{
        position: fixed !important;
        top: 0 !important;
        left: 0 !important;
        bottom: 0 !important;
        height: 100vh !important;
        width: 300px !important;
        min-width: 300px !important;
        max-width: 300px !important;
        z-index: 1000003 !important;
        background-color: {sidebar_bg} !important;
        border-right: 1px solid {sidebar_border} !important;
        box-shadow: 10px 0 35px rgba(0, 0, 0, 0.35) !important;
        transition: transform 300ms cubic-bezier(0.4, 0, 0.2, 1), min-width 300ms, max-width 300ms !important;
        overflow-y: auto !important;
    }}

    /* Backdrop overlay when sidebar is open */
    section[data-testid="stSidebar"][aria-expanded="true"]::after {{
        content: "" !important;
        position: fixed !important;
        top: 0 !important;
        left: 300px !important;
        width: calc(100vw - 300px) !important;
        height: 100vh !important;
        background-color: {backdrop_bg} !important;
        backdrop-filter: blur(2px) !important;
        -webkit-backdrop-filter: blur(2px) !important;
        z-index: 999998 !important;
        pointer-events: auto !important;
        cursor: pointer !important;
    }}

    /* Fixed Top-Left Hamburger Menu Button (☰) */
    .solarse-hamburger-btn {{
        position: fixed !important;
        top: 14px !important;
        left: 16px !important;
        width: 38px !important;
        height: 38px !important;
        border-radius: 9px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        z-index: 999995 !important;
        background-color: {hamburger_bg} !important;
        border: 1px solid {hamburger_border} !important;
        color: {hamburger_color} !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08) !important;
        transition: all 0.15s ease !important;
        outline: none !important;
        pointer-events: auto !important;
    }}

    .solarse-hamburger-btn:hover {{
        background-color: {hamburger_hover_bg} !important;
        border-color: #10b981 !important;
        color: #10b981 !important;
        transform: scale(1.04) !important;
    }}

    /* Close Button (×) inside Drawer Header */
    .solarse-close-btn {{
        width: 30px !important;
        height: 30px !important;
        border-radius: 7px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        background: transparent !important;
        border: 1px solid transparent !important;
        color: {close_btn_color} !important;
        cursor: pointer !important;
        transition: all 0.15s ease !important;
        margin-left: auto !important;
    }}

    .solarse-close-btn:hover {{
        background-color: {close_btn_hover_bg} !important;
        color: #ef4444 !important;
        border-color: rgba(239, 68, 68, 0.25) !important;
    }}

    /* Force all text elements inside sidebar to respect high-contrast theme tokens */
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] div {{
        color: {sidebar_text} !important;
    }}

    section[data-testid="stSidebar"] hr {{
        border-color: {sidebar_border} !important;
        margin: 14px 0 !important;
    }}

    /* Navigation Radio Items */
    section[data-testid="stSidebar"] div[role="radiogroup"] {{
        gap: 4px !important;
    }}

    section[data-testid="stSidebar"] div[role="radiogroup"] > label {{
        background-color: transparent !important;
        border: 1px solid transparent !important;
        border-radius: 8px !important;
        padding: 9px 12px !important;
        margin: 0 !important;
        transition: all 0.15s ease-in-out !important;
        cursor: pointer !important;
        color: {sidebar_text} !important;
        font-weight: 500 !important;
    }}

    section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {{
        background-color: {sidebar_hover_bg} !important;
        color: {sidebar_hover_text} !important;
    }}
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover p,
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover span {{
        color: {sidebar_hover_text} !important;
    }}

    /* Selected Active Navigation Item */
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
        background: {sidebar_active_bg} !important;
        border: 1px solid {sidebar_active_border} !important;
        border-left: 4.5px solid {sidebar_active_border} !important;
        color: {sidebar_active_text} !important;
        font-weight: 700 !important;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08) !important;
    }}

    section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p,
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) span,
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) div {{
        color: {sidebar_active_text} !important;
        font-weight: 700 !important;
    }}

    section[data-testid="stSidebar"] div[role="radiogroup"] input[type="radio"] {{
        display: none !important;
    }}

    /* Sidebar Buttons */
    section[data-testid="stSidebar"] .stButton button {{
        background-color: {sidebar_btn_bg} !important;
        color: {sidebar_btn_text} !important;
        border: 1px solid {sidebar_btn_border} !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        transition: all 0.15s ease !important;
    }}
    section[data-testid="stSidebar"] .stButton button:hover {{
        border-color: #10b981 !important;
    }}

    /* -------------------------------------------------------------------------
       3. CARDS, PANELS & DATA PRESENTATION
       ------------------------------------------------------------------------- */
    .kpi-card {{
        background: {card_bg};
        border: 1px solid {card_border};
        border-radius: 12px;
        padding: 18px 20px;
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.06);
        transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
        position: relative;
    }}
    .kpi-card:hover {{
        transform: translateY(-2px);
        box-shadow: 0 6px 14px 0 rgba(0, 0, 0, 0.1);
        border-color: #10b981;
    }}
    .kpi-top {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
    }}
    .kpi-title {{
        font-size: 11.5px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        color: {text_secondary};
    }}
    .kpi-icon-wrap {{
        width: 32px;
        height: 32px;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
    }}
    .kpi-value {{
        font-size: 27px;
        font-weight: 800;
        color: {text_primary};
        letter-spacing: -0.6px;
        line-height: 1.15;
    }}
    .kpi-sub {{
        font-size: 12px;
        font-weight: 500;
        color: {text_secondary};
        margin-top: 8px;
    }}

    .saas-panel {{
        background: {panel_bg};
        border: 1px solid {card_border};
        border-radius: 12px;
        padding: 20px 22px;
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.05);
        margin-bottom: 18px;
    }}
    .saas-panel-header {{
        font-size: 15px;
        font-weight: 700;
        color: {text_primary};
        margin-bottom: 12px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }}

    /* Badges */
    .saas-badge {{
        display: inline-flex;
        align-items: center;
        padding: 3px 10px;
        border-radius: 9999px;
        font-size: 11.5px;
        font-weight: 600;
        letter-spacing: -0.2px;
        line-height: 1.2;
    }}
    .badge-emerald {{ background-color: rgba(16, 185, 129, 0.15); color: #10b981; border: 1px solid rgba(16, 185, 129, 0.3); }}
    .badge-blue {{ background-color: rgba(2, 132, 199, 0.15); color: #38bdf8; border: 1px solid rgba(2, 132, 199, 0.3); }}
    .badge-amber {{ background-color: rgba(245, 158, 11, 0.15); color: #f59e0b; border: 1px solid rgba(245, 158, 11, 0.3); }}
    .badge-rose {{ background-color: rgba(225, 29, 72, 0.15); color: #fb7185; border: 1px solid rgba(225, 29, 72, 0.3); }}
    .badge-slate {{ background-color: rgba(100, 116, 139, 0.15); color: {text_secondary}; border: 1px solid rgba(100, 116, 139, 0.3); }}

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px !important;
        background-color: transparent !important;
        border-bottom: 1px solid {card_border} !important;
        padding-bottom: 2px !important;
        margin-bottom: 16px !important;
    }}
    .stTabs [data-baseweb="tab"] {{
        padding: 8px 16px !important;
        font-size: 13.5px !important;
        font-weight: 500 !important;
        color: {text_secondary} !important;
        border-radius: 6px 6px 0 0 !important;
        background: transparent !important;
        border: none !important;
    }}
    .stTabs [data-baseweb="tab"]:hover {{
        color: {text_primary} !important;
        background: {subtle_bg} !important;
    }}
    .stTabs [aria-selected="true"] {{
        color: #10b981 !important;
        font-weight: 700 !important;
        border-bottom: 2px solid #10b981 !important;
        background: transparent !important;
    }}

    /* Inputs, Selectboxes & Buttons */
    .stTextInput input, .stNumberInput input, .stDateInput input, .stSelectbox [data-baseweb="select"] {{
        border-radius: 8px !important;
        background-color: {input_bg} !important;
        color: {text_primary} !important;
        border: 1px solid {input_border} !important;
        font-size: 13.5px !important;
    }}
    .stTextInput input:focus, .stNumberInput input:focus, .stDateInput input:focus {{
        border-color: #10b981 !important;
    }}

    .stButton > button {{
        border-radius: 8px !important;
        font-size: 13.5px !important;
        font-weight: 600 !important;
        transition: all 0.15s ease-in-out !important;
    }}
    .stButton > button[kind="primary"] {{
        background-color: #059669 !important;
        color: #ffffff !important;
    }}
    .stButton > button[kind="primary"]:hover {{
        background-color: #047857 !important;
    }}

    /* Dataframes */
    .stDataFrame {{
        border-radius: 10px !important;
        border: 1px solid {card_border} !important;
        background-color: {card_bg} !important;
    }}
</style>
"""


def render_sidebar_brand(theme: str = "light", *args: Any, **kwargs: Any) -> str:
    """Renders the executive sidebar logo and brand title with optimal theme contrast."""
    resolved_theme = kwargs.get("theme", theme)
    is_dark = resolved_theme == "dark"
    title_color = "#ffffff" if is_dark else "#0f172a"
    sub_color = "#34d399" if is_dark else "#047857"
    border_color = "#1e2c47" if is_dark else "#e2e8f0"

    return f"""
    <div style="padding: 4px 2px 14px 2px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid {border_color}; margin-bottom: 12px; padding-right: 36px;">
        <div style="display: flex; align-items: center; gap: 10px;">
            <div style="width: 36px; height: 36px; border-radius: 9px; background: linear-gradient(135deg, #10b981 0%, #047857 100%); display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 12px rgba(16, 185, 129, 0.4); flex-shrink: 0;">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                    <circle cx="12" cy="12" r="4"></circle>
                    <path d="M12 2v2"></path><path d="M12 20v2"></path>
                    <path d="m4.93 4.93 1.41 1.41"></path><path d="m17.66 17.66 1.41 1.41"></path>
                    <path d="M2 12h2"></path><path d="M20 12h2"></path>
                    <path d="m6.34 17.66-1.41 1.41"></path><path d="m19.07 4.93-1.41 1.41"></path>
                </svg>
            </div>
            <div>
                <div style="font-size: 17px; font-weight: 800; color: {title_color}; letter-spacing: -0.4px; line-height: 1.1;">SolarSettle</div>
                <div style="font-size: 11px; font-weight: 700; color: {sub_color}; letter-spacing: 0.2px; margin-top: 2px;">Enterprise Net-Metering</div>
            </div>
        </div>
    </div>
    """


def render_drawer_script(theme: str = "light", *args: Any, **kwargs: Any) -> str:
    """Returns iframe script connecting outside backdrop click, ESC key, and nav auto-close to Streamlit's native sidebar controls."""
    return """
<script>
(function() {
    try {
        const parentDoc = window.parent.document;

        function getCollapseBtn() {
            return parentDoc.querySelector('[data-testid="stSidebarCollapseButton"] button')
                || parentDoc.querySelector('button[aria-label="Collapse sidebar"]');
        }

        // Close on click outside (clientX > 300px when drawer is expanded)
        parentDoc.addEventListener('click', function(e) {
            const sidebar = parentDoc.querySelector('section[data-testid="stSidebar"]');
            if (sidebar && sidebar.getAttribute('aria-expanded') === 'true') {
                if (e.clientX > 300) {
                    const btn = getCollapseBtn();
                    if (btn) btn.click();
                }
            }
        }, true);

        // Escape key to close
        parentDoc.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') {
                const sidebar = parentDoc.querySelector('section[data-testid="stSidebar"]');
                if (sidebar && sidebar.getAttribute('aria-expanded') === 'true') {
                    const btn = getCollapseBtn();
                    if (btn) btn.click();
                }
            }
        });

        // Close drawer when a navigation radio item is selected
        function bindRadioClose() {
            const sidebar = parentDoc.querySelector('section[data-testid="stSidebar"]');
            if (sidebar) {
                const labels = sidebar.querySelectorAll('div[role="radiogroup"] label');
                labels.forEach(lbl => {
                    if (!lbl._boundDrawerAutoClose) {
                        lbl._boundDrawerAutoClose = true;
                        lbl.addEventListener('click', () => {
                            setTimeout(() => {
                                const btn = getCollapseBtn();
                                if (btn) btn.click();
                            }, 250);
                        });
                    }
                });
            }
        }

        bindRadioClose();
        setInterval(bindRadioClose, 1000);
    } catch (err) {
        // Safe cross-origin fallback
    }
})();
</script>
"""


def render_sidebar_system_status(consumer_count: int = 0, reading_count: int = 0, theme: str = "light", *args: Any, **kwargs: Any) -> str:
    """Renders a high-contrast system health badge in the sidebar for both Light and Dark modes."""
    resolved_theme = kwargs.get("theme", theme)
    is_dark = resolved_theme == "dark"
    card_bg = "#111a2e" if is_dark else "#f8fafc"
    card_border = "#1e2c47" if is_dark else "#e2e8f0"
    title_color = "#cbd5e1" if is_dark else "#475569"
    text_color = "#f8fafc" if is_dark else "#0f172a"
    pill_color = "#34d399" if is_dark else "#059669"

    return f"""
    <div style="background: {card_bg}; border: 1px solid {card_border}; border-radius: 9px; padding: 12px 14px; margin-top: 8px;">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
            <div style="font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; color: {title_color};">System Status</div>
            <div style="display: flex; align-items: center; gap: 6px;">
                <span style="width: 8px; height: 8px; border-radius: 50%; background-color: #10b981; display: inline-block; box-shadow: 0 0 8px #10b981;"></span>
                <span style="font-size: 11px; font-weight: 700; color: {pill_color};">ONLINE</span>
            </div>
        </div>
        <div style="font-size: 11.5px; color: {text_color}; font-weight: 500; line-height: 1.4;">
            <strong>{consumer_count}</strong> Registered Consumers<br>
            <strong>{reading_count}</strong> Verified Readings
        </div>
    </div>
    """


def render_page_header(title: str = "", subtitle: str = "", badge_text: str = "", theme: str = "light", *args: Any, **kwargs: Any) -> str:
    """Renders a standardized page banner with title, description, and status pill."""
    resolved_theme = kwargs.get("theme", theme)
    is_dark = resolved_theme == "dark"
    text_color = "#f8fafc" if is_dark else "#0f172a"
    sub_color = "#94a3b8" if is_dark else "#475569"
    border_color = "#1e293b" if is_dark else "#e2e8f0"
    badge_html = f"""<span class="saas-badge badge-emerald">{badge_text}</span>""" if badge_text else ""

    return f"""
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; padding-bottom: 14px; border-bottom: 1px solid {border_color};">
        <div>
            <h2 style="font-size: 22px; font-weight: 800; color: {text_color}; letter-spacing: -0.5px; margin: 0 0 4px 0;">{title}</h2>
            <p style="font-size: 13.5px; color: {sub_color}; margin: 0;">{subtitle}</p>
        </div>
        <div>
            {badge_html}
        </div>
    </div>
    """


def render_kpi_card(
    title: str = "",
    value: str = "",
    subtext: str = "",
    icon_name: str = "zap",
    bg_color: str = "#ecfdf5",
    border_accent: str = "#10b981",
    theme: str = "light",
    *args: Any,
    **kwargs: Any,
) -> str:
    """Generates a theme-aware SaaS KPI card."""
    resolved_theme = kwargs.get("theme", theme)
    is_dark = resolved_theme == "dark"
    icon_svg = SVG_ICONS.get(icon_name, SVG_ICONS["zap"])
    card_bg = "#0f172a" if is_dark else "#ffffff"
    card_border = "#1e293b" if is_dark else "#e2e8f0"
    val_color = "#f8fafc" if is_dark else "#0f172a"
    sub_color = "#94a3b8" if is_dark else "#475569"
    title_color = "#cbd5e1" if is_dark else "#64748b"
    icon_bg = "#16233b" if is_dark else bg_color

    return f"""
    <div class="kpi-card" style="border-top: 3px solid {border_accent}; background-color: {card_bg}; border-color: {card_border};">
        <div class="kpi-top">
            <span class="kpi-title" style="color: {title_color};">{title}</span>
            <div class="kpi-icon-wrap" style="background-color: {icon_bg};">
                {icon_svg}
            </div>
        </div>
        <div class="kpi-value" style="color: {val_color};">{value}</div>
        <div class="kpi-sub" style="color: {sub_color};">{subtext}</div>
    </div>
    """


def render_status_pill(status: str = "", *args: Any, **kwargs: Any) -> str:
    """Return an HTML badge corresponding to settlement and subsidy status."""
    st_upper = str(status).upper()
    if st_upper in ("ACCEPTED", "PASSED_WAITING_DISBURSEMENT", "DISBURSED", "COMPLIANT"):
        return f'<span class="saas-badge badge-emerald">{status}</span>'
    elif st_upper in ("PENDING_INSPECTION", "ON_SCHEDULE", "DOMESTIC"):
        return f'<span class="saas-badge badge-blue">{status}</span>'
    elif st_upper in ("EXPIRING_SOON", "REJECTED_ESTIMATED", "FORFEITURE_ACTIVE"):
        return f'<span class="saas-badge badge-amber">{status}</span>'
    elif st_upper in ("LAPSED", "INSPECTION_FAILED", "OVERDUE"):
        return f'<span class="saas-badge badge-rose">{status}</span>'
    else:
        return f'<span class="saas-badge badge-slate">{status}</span>'


def render_notification_banner(notif: dict[str, Any] | None = None, theme: str = "light", *args: Any, **kwargs: Any) -> str:
    """Renders a single notification card."""
    if notif is None:
        notif = {}
    resolved_theme = kwargs.get("theme", theme)
    is_dark = resolved_theme == "dark"
    lvl = notif.get("level", "info")
    badge_cls = {
        "critical": "badge-rose",
        "warning": "badge-amber",
        "success": "badge-emerald",
        "info": "badge-blue",
    }.get(lvl, "badge-slate")

    border_color = {
        "critical": "#e11d48",
        "warning": "#f59e0b",
        "success": "#10b981",
        "info": "#0284c7",
    }.get(lvl, "#64748b")

    card_bg = "#111c33" if is_dark else "#ffffff"
    card_border = "#1e293b" if is_dark else "#e2e8f0"
    title_color = "#f8fafc" if is_dark else "#0f172a"
    msg_color = "#cbd5e1" if is_dark else "#475569"

    return f"""
    <div style="background: {card_bg}; border: 1px solid {card_border}; border-left: 4px solid {border_color}; border-radius: 9px; padding: 14px 16px; margin-bottom: 10px;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
            <div style="font-size: 13.5px; font-weight: 700; color: {title_color};">{notif.get('title')}</div>
            <span class="saas-badge {badge_cls}">{notif.get('category')}</span>
        </div>
        <div style="font-size: 12.5px; color: {msg_color}; line-height: 1.45;">
            {notif.get('message')}
        </div>
    </div>
    """


# Backward compatibility default CSS
CUSTOM_CSS = get_theme_css("light")
