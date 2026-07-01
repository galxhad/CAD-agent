"""
Engineering rule-checker for the AeroCAD bracket.

Each finding is a dict with:
  id            - e.g. "F-001"
  severity      - "high" | "medium" | "low"
  category      - "stress" | "manufacture" | "weight"
  title         - short human-readable title
  region        - geometry region_id to highlight in viewport
  narrative     - full engineering explanation (3–5 sentences)
  recommendation - one-line fix
"""


def review_design(bracket):
    findings = []
    p = bracket

    # ── F-001: Sharp internal corner ─────────────────────────────
    if p["fillet_radius"] < 2:
        findings.append({
            "id":       "F-001",
            "severity": "high",
            "category": "stress",
            "title":    "Sharp internal corner — stress riser",
            "region":   "corner",
            "narrative": (
                "The internal corner at the flange intersection has an effective radius of "
                f"{p['fillet_radius']} mm, which is below the minimum recommended 2 mm. "
                "Sharp re-entrant corners act as stress concentrators: under the "
                f"specified {p['load']} N load, peak stress at this corner can exceed "
                "the nominal section stress by a factor of 2–4×, depending on the "
                "notch sensitivity of the material. "
                "For 6061-T6 aluminium under cyclic loading, this geometry is a "
                "likely crack-initiation site and reduces fatigue life significantly."
            ),
            "recommendation": "Add a fillet of at least 3 mm at the flange intersection.",
        })

    # ── F-002: Hole edge distance ─────────────────────────────────
    if p["hole_edge_distance"] < 10:
        findings.append({
            "id":       "F-002",
            "severity": "medium",
            "category": "manufacture",
            "title":    "Mounting hole too close to free edge",
            "region":   "hole_edge",
            "narrative": (
                f"The mounting hole centre is {p['hole_edge_distance']} mm from the "
                "free edge of the bracket. For a hole radius of 4 mm, the recommended "
                "minimum edge distance is 1.5–2× the hole diameter (12–16 mm) per "
                "aerospace bearing-stress guidelines. "
                "Insufficient edge distance increases the bearing stress at the fastener "
                "hole and raises the likelihood of edge shear-out failure under "
                "peak or off-axis loading. "
                "This is especially relevant for 6061-T6, which has moderate bearing "
                "strength relative to its tensile strength."
            ),
            "recommendation": "Increase hole edge distance to at least 12 mm.",
        })

    # ── F-003: Excess web material ───────────────────────────────
    if p["web_width"] > 50:
        findings.append({
            "id":       "F-003",
            "severity": "low",
            "category": "weight",
            "title":    "Excess gusset material — weight reduction opportunity",
            "region":   "web",
            "narrative": (
                f"The web / gusset width of {p['web_width']} mm is larger than structurally "
                "necessary for the applied load. "
                "Load-path analysis of similar L-bracket geometries shows that the "
                "central gusset region typically carries less than 15% of the peak "
                "load flux once the flanges are sized to carry the primary bending "
                "and shear. "
                "Material can be removed by reducing the web width or introducing a "
                "triangular lightening pocket without measurable increase in deflection. "
                "For a mass-critical aerospace application, this represents a "
                "straightforward weight reduction at low risk."
            ),
            "recommendation": "Reduce web width to 45 mm and add a lightening pocket.",
        })

    return findings
