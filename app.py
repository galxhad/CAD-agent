"""
AeroCAD Agent — Streamlit application entry point.

Session-state machine:
  "idle"      -> show 3D model, "Run Review" button
  "reviewed"  -> show findings, clickable inspection, "Optimise" button
  "optimized" -> show reasoning + before/after comparison

Run with:
    streamlit run app.py
"""

import time
import streamlit as st

from renderer import render_bracket, REGION_CATEGORY, GLOW_PALETTE
from rules    import review_design
from agent    import optimize_bracket, generate_reasoning
from ui       import (
    inject_css,
    finding_card_html,
    finding_detail_html,
    param_table_html,
)

# ─────────────────────────────────────────────────────────────────
# Page config (must be first Streamlit call)
# ─────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AeroCAD Agent",
    layout="wide",
    initial_sidebar_state="collapsed",
)
inject_css()

# ─────────────────────────────────────────────────────────────────
# Baseline bracket parameters
# ─────────────────────────────────────────────────────────────────
BASE_BRACKET = {
    "thickness":          8,
    "fillet_radius":      0,
    "hole_edge_distance": 5,
    "web_width":          60,
    "material":           "6061-T6",
    "load":               500,
    "pocket":             False,
}

# ─────────────────────────────────────────────────────────────────
# Session state initialisation
# ─────────────────────────────────────────────────────────────────
DEFAULTS = {
    "phase":            "idle",   # idle | reviewed | optimized
    "highlight_region": None,
    "findings":         [],
    "optimized":        None,
    "reasoning":        "",
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ─────────────────────────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────────────────────────
st.markdown("""
<div style="display:flex; align-items:baseline; gap:14px; padding:8px 0 2px 0;">
    <span style="font-size:22px; font-weight:700; color:#e6edf3; letter-spacing:-0.3px;">
        AeroCAD Agent
    </span>
    <span style="color:#7d8590; font-size:13px;">
        AI-native design review &middot; Aerospace bracket prototype
    </span>
</div>
<hr style="border:none; border-top:1px solid #21262d; margin:4px 0 14px 0;">
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────
# Layout: left panel | 3D viewport  (ratio 1 : 2)
# ─────────────────────────────────────────────────────────────────
col_left, col_right = st.columns([1, 2], gap="medium")


# ═══════════════════════════════════════════════════════════════════
# LEFT PANEL — controls + findings
# ═══════════════════════════════════════════════════════════════════
with col_left:

    # ── Bracket spec card ───────────────────────────────────────
    with st.expander("Bracket specification", expanded=False):
        cols = st.columns(2)
        spec_items = [
            ("Material",   BASE_BRACKET["material"]),
            ("Load",       f"{BASE_BRACKET['load']} N"),
            ("Thickness",  f"{BASE_BRACKET['thickness']} mm"),
            ("Fillet r",   f"{BASE_BRACKET['fillet_radius']} mm"),
            ("Edge dist.", f"{BASE_BRACKET['hole_edge_distance']} mm"),
            ("Web width",  f"{BASE_BRACKET['web_width']} mm"),
        ]
        for i, (label, val) in enumerate(spec_items):
            with cols[i % 2]:
                st.metric(label, val)

    st.markdown("")

    # ── Run Review button ───────────────────────────────────────
    if st.button(
        "Run Agent Review",
        type="primary",
        use_container_width=True,
        key="btn_review",
    ):
        with st.spinner("Reviewing design..."):
            time.sleep(0.4)
            st.session_state.findings         = review_design(BASE_BRACKET)
            st.session_state.phase            = "reviewed"
            st.session_state.highlight_region = None
            st.session_state.optimized        = None
            st.session_state.reasoning        = ""
        st.rerun()

    # ── Findings section (reviewed + optimized phases) ──────────
    if st.session_state.phase in ("reviewed", "optimized"):
        n = len(st.session_state.findings)

        if n == 0:
            st.success("No issues found — design passes all checks.")
        else:
            st.markdown(
                f'<div class="section-header">{n} issue{"s" if n > 1 else ""} found '
                f'&mdash; click to inspect in viewport</div>',
                unsafe_allow_html=True,
            )

            for finding in st.session_state.findings:
                is_sel = st.session_state.highlight_region == finding["region"]

                st.markdown(finding_card_html(finding, selected=is_sel),
                            unsafe_allow_html=True)

                if is_sel:
                    st.markdown(finding_detail_html(finding),
                                unsafe_allow_html=True)

                btn_label = "Inspecting" if is_sel else "Inspect"
                if st.button(btn_label, key=f"btn_{finding['id']}",
                             use_container_width=True):
                    st.session_state.highlight_region = (
                        None if is_sel else finding["region"]
                    )
                    st.rerun()

                st.markdown("<div style='height:2px'></div>",
                            unsafe_allow_html=True)

        # ── Optimise button (reviewed phase only) ────────────────
        if st.session_state.phase == "reviewed":
            st.markdown("---")

            if st.button(
                "Generate Optimised Design",
                type="primary",
                use_container_width=True,
                key="btn_optimise",
            ):
                workflow_steps = [
                    ("Analyzing geometry",                 0.35),
                    ("Checking manufacturability",         0.35),
                    ("Evaluating structural concerns",     0.35),
                    ("Identifying weight reduction zones", 0.35),
                    ("Generating modification plan",       0.35),
                    ("Creating optimised design",          0.25),
                ]

                with st.status("Agent running workflow...", expanded=True) as status:
                    for label, delay in workflow_steps:
                        st.write(label)
                        time.sleep(delay)

                    st.session_state.optimized = optimize_bracket(
                        BASE_BRACKET, st.session_state.findings
                    )
                    st.session_state.reasoning = generate_reasoning(
                        BASE_BRACKET, st.session_state.findings
                    )
                    status.update(
                        label="Optimisation complete",
                        state="complete",
                        expanded=False,
                    )

                st.session_state.phase            = "optimized"
                st.session_state.highlight_region = None
                st.rerun()

    # ── Parameter comparison (optimized phase) ──────────────────
    if st.session_state.phase == "optimized" and st.session_state.optimized:
        st.markdown(
            '<div class="section-header">Parameter changes</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            param_table_html(BASE_BRACKET, st.session_state.optimized),
            unsafe_allow_html=True,
        )

    # ── Reset button (always available after first run) ─────────
    if st.session_state.phase != "idle":
        st.markdown("")
        if st.button("Reset", use_container_width=True, key="btn_reset"):
            for k, v in DEFAULTS.items():
                st.session_state[k] = v
            st.rerun()


# ═══════════════════════════════════════════════════════════════════
# RIGHT PANEL — 3D viewport
# ═══════════════════════════════════════════════════════════════════
with col_right:

    # ── idle: plain 3D preview ──────────────────────────────────
    if st.session_state.phase == "idle":
        st.plotly_chart(
            render_bracket(BASE_BRACKET, "Original Design — 3D Preview"),
            use_container_width=True,
        )
        st.markdown(
            '<div class="viewport-label">'
            'Orbit: left-drag &nbsp;&middot;&nbsp; Zoom: scroll &nbsp;&middot;&nbsp; '
            'Pan: right-drag'
            '</div>',
            unsafe_allow_html=True,
        )
        st.info(
            "Click **Run Agent Review** to let the agent analyse "
            "this bracket for structural issues."
        )

    # ── reviewed: live highlighted viewport ─────────────────────
    elif st.session_state.phase == "reviewed":
        highlight = st.session_state.highlight_region

        if highlight:
            cat   = REGION_CATEGORY.get(highlight, "stress")
            color = GLOW_PALETTE[cat]["color"]
            label = GLOW_PALETTE[cat]["label"]
            st.markdown(
                f'<div class="highlight-banner" style="border-left-color:{color}; color:{color};">'
                f'Highlighting: <strong>{label}</strong> &mdash; '
                f'<span style="color:#c9d1d9;">{highlight.replace("_"," ")}</span></div>',
                unsafe_allow_html=True,
            )

        st.plotly_chart(
            render_bracket(
                BASE_BRACKET,
                "Original Design",
                highlight_region=highlight,
            ),
            use_container_width=True,
        )
        st.markdown(
            '<div class="viewport-label">'
            'Orbit: left-drag &nbsp;&middot;&nbsp; Zoom: scroll &nbsp;&middot;&nbsp; '
            'Click a finding to highlight its region'
            '</div>',
            unsafe_allow_html=True,
        )

    # ── optimized: reasoning + before/after tabs ─────────────────
    elif st.session_state.phase == "optimized":

        if st.session_state.reasoning:
            st.markdown(
                '<div class="section-header">Agent reasoning</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="reasoning-block">{st.session_state.reasoning}</div>',
                unsafe_allow_html=True,
            )

        tab_orig, tab_opt = st.tabs(["Original", "Optimised"])

        with tab_orig:
            st.plotly_chart(
                render_bracket(BASE_BRACKET, "Original Design"),
                use_container_width=True,
                key="fig_orig",
            )

        with tab_opt:
            st.plotly_chart(
                render_bracket(
                    st.session_state.optimized,
                    "Optimised Design",
                ),
                use_container_width=True,
                key="fig_opt",
            )
