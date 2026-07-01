"""
AeroCAD Agent — UI theme helpers.
Call inject_css() once at the top of app.py.
"""

import streamlit as st

# Severity → visual token mapping (no emoji — color + label only)
SEVERITY = {
    "high": {
        "color":      "#ff3b5c",
        "bg":         "#1f1318",
        "border_dim": "#3a1820",
        "label":      "HIGH",
    },
    "medium": {
        "color":      "#ff9f0a",
        "bg":         "#1f1810",
        "border_dim": "#3a2810",
        "label":      "MEDIUM",
    },
    "low": {
        "color":      "#ffd60a",
        "bg":         "#1c1c10",
        "border_dim": "#33330f",
        "label":      "LOW",
    },
}

CATEGORY_LABEL = {
    "stress":      "Structural",
    "manufacture": "Manufacturing",
    "weight":      "Weight",
}


def inject_css():
    st.markdown("""
<style>
/* ── App shell ──────────────────────────────────────────────── */
.stApp {
    background-color: #0d1117;
    color: #e6edf3;
    font-family: "Inter", ui-monospace, system-ui, sans-serif;
}

#MainMenu  { visibility: hidden; }
footer     { visibility: hidden; }
header     { visibility: hidden; }

.block-container {
    padding-top: 0.75rem !important;
    padding-bottom: 1rem;
    max-width: 100% !important;
}

/* ── Finding cards ───────────────────────────────────────────── */
.finding-card {
    border-radius: 8px;
    padding: 10px 14px;
    margin-bottom: 6px;
    border: 1.5px solid #21262d;
    transition: border-color 0.15s ease;
}
.finding-card.selected {
    border-color: #58a6ff !important;
    box-shadow: 0 0 0 2px #1f3a5f;
}
.severity-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 8px;
    flex-shrink: 0;
}
.severity-badge {
    display: inline-block;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    padding: 1px 6px;
    border-radius: 4px;
    margin-left: 8px;
    vertical-align: middle;
}
.finding-title {
    font-size: 13.5px;
    font-weight: 600;
    color: #e6edf3;
}
.finding-id {
    font-size: 11px;
    color: #7d8590;
    margin-top: 1px;
}
.finding-detail {
    background: #161b22;
    border-left: 3px solid #30363d;
    padding: 8px 12px;
    border-radius: 0 0 6px 6px;
    margin-bottom: 4px;
    font-size: 13px;
    color: #c9d1d9;
    line-height: 1.55;
}
.finding-fix {
    margin-top: 6px;
    font-size: 12px;
    color: #58a6ff;
}

/* ── Parameter comparison table ─────────────────────────────── */
.param-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.param-table th {
    background: #161b22;
    color: #7d8590;
    font-weight: 600;
    padding: 6px 10px;
    text-align: left;
    border-bottom: 1px solid #30363d;
}
.param-table td {
    padding: 5px 10px;
    border-bottom: 1px solid #21262d;
    color: #c9d1d9;
}
.param-table .improved  { color: #3fb950; font-weight: 600; }
.param-table .worsened  { color: #ff3b5c; font-weight: 600; }
.param-table .unchanged { color: #7d8590; }

/* ── Reasoning block ─────────────────────────────────────────── */
.reasoning-block {
    background: #161b22;
    border: 1px solid #30363d;
    border-left: 3px solid #58a6ff;
    border-radius: 6px;
    padding: 14px 16px;
    font-size: 13.5px;
    color: #c9d1d9;
    line-height: 1.65;
    margin-bottom: 12px;
}

/* ── Viewport label ──────────────────────────────────────────── */
.viewport-label {
    font-size: 12px;
    color: #7d8590;
    text-align: center;
    padding-top: 4px;
}

/* ── Section header ──────────────────────────────────────────── */
.section-header {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #7d8590;
    margin: 12px 0 6px 0;
}

/* ── Highlight banner ─────────────────────────────────────────── */
.highlight-banner {
    font-size: 13px;
    margin-bottom: 4px;
    padding: 6px 10px;
    border-radius: 6px;
    background: #161b22;
    border-left: 3px solid;
}

/* ── Streamlit button overrides ──────────────────────────────── */
.stButton > button {
    border-radius: 6px !important;
    font-size: 13px !important;
    font-family: "Inter", sans-serif !important;
}
</style>
""", unsafe_allow_html=True)


def finding_card_html(finding, selected=False):
    """Return the HTML string for a finding card header."""
    s   = SEVERITY[finding["severity"]]
    sel = "selected" if selected else ""
    cat_label = CATEGORY_LABEL.get(finding["category"], "")

    badge_style = (
        f"background:{s['color']}22; color:{s['color']};"
        f" border:1px solid {s['color']}44;"
    )

    return f"""
<div class="finding-card {sel}" style="background:{s['bg']}; border-color:{'#58a6ff' if selected else s['border_dim']};">
    <div style="display:flex; align-items:flex-start;">
        <span class="severity-dot" style="background:{s['color']}; margin-top:5px;"></span>
        <div style="flex:1;">
            <div class="finding-title">{finding['title']}</div>
            <div class="finding-id">{finding['id']} &middot; {cat_label}
                <span class="severity-badge" style="{badge_style}">{s['label']}</span>
            </div>
        </div>
    </div>
</div>"""


def finding_detail_html(finding):
    """Return the HTML for the expanded narrative + recommendation."""
    s = SEVERITY[finding["severity"]]
    return f"""
<div class="finding-detail" style="border-left-color:{s['color']};">
    {finding['narrative']}
    <div class="finding-fix"><strong>Recommended fix:</strong> {finding['recommendation']}</div>
</div>"""


def param_table_html(original, optimized):
    """Return an HTML comparison table of bracket parameters."""
    params = [
        ("thickness",         "Plate thickness", "mm"),
        ("fillet_radius",     "Fillet radius",   "mm"),
        ("hole_edge_distance","Edge distance",   "mm"),
        ("web_width",         "Web width",       "mm"),
    ]

    rows = ""
    for key, label, unit in params:
        orig = original.get(key, "—")
        opt  = optimized.get(key, "—")
        if isinstance(orig, (int, float)) and isinstance(opt, (int, float)):
            delta = opt - orig
            if delta < 0:
                opt_str = (
                    f'<span class="improved">{opt} {unit} '
                    f'<small>({delta:+.0f})</small></span>'
                )
            elif delta > 0:
                opt_str = (
                    f'<span class="worsened">{opt} {unit} '
                    f'<small>({delta:+.0f})</small></span>'
                )
            else:
                opt_str = f'<span class="unchanged">{opt} {unit}</span>'
        else:
            opt_str = f'<span class="unchanged">{opt}</span>'

        rows += f"""
<tr>
    <td>{label}</td>
    <td>{orig} {unit}</td>
    <td>{opt_str}</td>
</tr>"""

    return f"""
<table class="param-table">
<thead>
<tr><th>Parameter</th><th>Original</th><th>Optimised</th></tr>
</thead>
<tbody>{rows}</tbody>
</table>"""
