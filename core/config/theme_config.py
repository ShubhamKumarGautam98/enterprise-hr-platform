"""
core/config/theme_config.py
────────────────────────────
Design token registry + complete embedded CSS.

All styles are generated here so the app works without
any external CSS files. The iframe in page_layout.py
injects get_css_variables() + get_all_embedded_css()
directly into the <style> block.
"""


def get_css_variables() -> str:
    return """
:root {

    /* COLORS */
    --color-primary: #2563EB;
    --color-primary-hover: #1D4ED8;

    --color-page-bg: #F1F5F9;
    --color-card-bg: #FFFFFF;
    --color-sidebar-bg: #FFFFFF;
    --color-topbar-bg: #FFFFFF;

    --color-text-primary: #0F172A;
    --color-text-secondary: #334155;
    --color-text-muted: #64748B;
    --color-text-disabled: #94A3B8;
    --color-text-inverse: #FFFFFF;

    --color-border: #E2E8F0;
    --color-border-strong: #CBD5E1;

    --color-hover-bg: #F8FAFC;

    --color-active-bg: #DBEAFE;
    --color-active-text: #1D4ED8;

    --color-placeholder-bg: #F8FAFC;
    --color-placeholder-border: #CBD5E1;

    --color-chip-bg: #EFF6FF;

    --color-success: #10B981;
    --color-warning: #F59E0B;
    --color-danger: #EF4444;
    --color-info: #3B82F6;

    --color-success-light: #D1FAE5;
    --color-warning-light: #FEF3C7;
    --color-danger-light: #FEE2E2;
    --color-info-light: #DBEAFE;

    /* TYPOGRAPHY */
    --font-primary: 'Inter', 'Segoe UI', sans-serif;
    --font-mono: 'JetBrains Mono', monospace;

    --font-weight-regular: 400;
    --font-weight-medium: 500;
    --font-weight-semibold: 600;
    --font-weight-bold: 700;
    --font-weight-black: 800;

    --text-2xs: 10px;
    --text-xs: 12px;
    --text-sm: 13px;
    --text-base: 14px;
    --text-md: 15px;
    --text-lg: 18px;
    --text-xl: 20px;
    --text-2xl: 24px;
    --text-3xl: 30px;
    --text-4xl: 36px;

    --leading-tight: 1.2;
    --leading-normal: 1.5;

    --tracking-wide: 0.08em;

    /* SPACING */
    --space-1: 4px;
    --space-2: 8px;
    --space-3: 12px;
    --space-4: 16px;
    --space-5: 20px;
    --space-6: 24px;
    --space-7: 32px;
    --space-8: 40px;

    /* RADII */
    --radius-sm: 6px;
    --radius-md: 8px;
    --radius-lg: 12px;
    --radius-xl: 16px;
    --radius-full: 999px;

    /* SHADOWS */
    --shadow-xs: 0 1px 2px rgba(0,0,0,0.04);
    --shadow-sm: 0 2px 4px rgba(0,0,0,0.06);

    /* LAYOUT */
    --layout-sidebar-width: 260px;
    --layout-topbar-height: 64px;
    --layout-workspace-padding: 24px;
    --layout-card-gap: 16px;
}
"""
