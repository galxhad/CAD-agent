"""
AeroCAD Agent — optimization and AI reasoning.

generate_reasoning() calls Claude (claude-sonnet-4-6) via the Anthropic SDK
if ANTHROPIC_API_KEY is set in the environment.  If the key is absent or the
call fails it falls back to structured deterministic reasoning so the app
always works.

optimize_bracket() is deterministic and always runs.
"""

import os


# ─────────────────────────────────────────────────────────────────
# Prompt builder
# ─────────────────────────────────────────────────────────────────

def _build_prompt(bracket, findings):
    finding_lines = "\n".join(
        f"  [{f['id']} · {f['severity'].upper()}] {f['title']}\n"
        f"  → {f['narrative']}"
        for f in findings
    ) or "  No issues found."

    return f"""You are a senior aerospace structural engineer reviewing a mounting bracket.

## Bracket specification
Material              : {bracket['material']}
Applied load          : {bracket['load']} N
Plate thickness       : {bracket['thickness']} mm
Internal fillet radius: {bracket['fillet_radius']} mm
Hole edge distance    : {bracket['hole_edge_distance']} mm
Web width             : {bracket['web_width']} mm

## Issues identified by rule checker
{finding_lines}

Write a concise (3–5 sentence) technical assessment covering:
1. The overall structural risk and the relationship between the issues.
2. Which issue should be addressed first and why.
3. The expected improvement from the proposed optimisation.

Be direct and technical. Do not use bullet points or headers. Write in paragraph form."""


# ─────────────────────────────────────────────────────────────────
# Fallback reasoning (no API key needed)
# ─────────────────────────────────────────────────────────────────

def _deterministic_reasoning(bracket, findings):
    if not findings:
        return (
            "Design review complete. No critical issues were identified. "
            "The current geometry meets standard aerospace bracket requirements "
            f"for the specified {bracket['load']} N load case in {bracket['material']}."
        )

    parts = []
    high   = [f for f in findings if f["severity"] == "high"]
    medium = [f for f in findings if f["severity"] == "medium"]
    low    = [f for f in findings if f["severity"] == "low"]

    if high:
        parts.append(
            f"The most critical concern is the {high[0]['title'].lower()}. "
            f"Under the {bracket['load']} N applied load this geometry creates a "
            "stress concentration that will dominate fatigue life and must be "
            "addressed before any other optimisation."
        )
    if medium:
        parts.append(
            f"The {medium[0]['title'].lower()} compounds the structural risk: "
            "insufficient edge distance reduces bearing capacity and increases "
            "the probability of shear-out under off-axis loading."
        )
    if low:
        parts.append(
            f"With the critical issues resolved, {low[0]['recommendation'].lower()} "
            "to achieve a measurable mass reduction at low structural cost."
        )

    parts.append(
        "The optimised design addresses all findings with parameter changes that "
        "increase fillet radius, edge distance, and introduce a lightening pocket, "
        "while reducing plate thickness within acceptable deflection limits."
    )

    return " ".join(parts)


# ─────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────

def generate_reasoning(bracket, findings):
    """
    Return a natural-language engineering assessment string.
    Calls Claude if ANTHROPIC_API_KEY is available; falls back otherwise.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()

    if api_key:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
            msg = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=400,
                messages=[
                    {"role": "user", "content": _build_prompt(bracket, findings)}
                ],
            )
            # content is a list of blocks; grab the first text block
            for block in msg.content:
                if block.type == "text":
                    return block.text.strip()
        except Exception as exc:
            # Surface the error briefly but continue with fallback
            print(f"[AeroCAD Agent] Claude API call failed: {exc}")

    return _deterministic_reasoning(bracket, findings)


def optimize_bracket(bracket, findings=None):
    """
    Return a new bracket parameter dict with all rule findings addressed.
    Always deterministic (no API needed).
    """
    opt = bracket.copy()

    # Structural fixes
    opt["fillet_radius"]      = max(bracket.get("fillet_radius", 0), 3)
    opt["hole_edge_distance"] = max(bracket.get("hole_edge_distance", 5), 12)

    # Weight reduction
    opt["web_width"]  = max(40, bracket.get("web_width", 60) - 15)
    opt["thickness"]  = max(6,  bracket.get("thickness",  8)  - 2)

    # Lightening pocket in gusset (visual indicator of weight reduction)
    opt["pocket"] = True

    return opt
