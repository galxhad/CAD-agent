import plotly.graph_objects as go
import numpy as np
from geometry import build_bracket

# ─────────────────────────────────────────────────────────────────
# Color tokens
# ─────────────────────────────────────────────────────────────────
COLOR_BODY      = "#aab4c6"   # brushed aluminium
COLOR_EDGE      = "#3d4452"   # subtle silhouette line
COLOR_BG        = "#0d1117"   # near-black viewport

GLOW_PALETTE = {
    "stress":      {"color": "#ff3b5c", "label": "Stress Concentration"},
    "manufacture": {"color": "#ff9f0a", "label": "Manufacturability Issue"},
    "weight":      {"color": "#ffd60a", "label": "Weight Reduction Zone"},
}

REGION_CATEGORY = {
    "corner":         "stress",
    "hole_edge":      "manufacture",
    "vertical_holes": "manufacture",
    "web":            "weight",
}


# ─────────────────────────────────────────────────────────────────
# Smooth glow halo — concentric soft spheres, not duplicated geometry
# ─────────────────────────────────────────────────────────────────
def _uv_sphere(cx, cy, cz, radius, n_u=28, n_v=18):
    """Smooth UV sphere mesh centred at (cx, cy, cz). Returns (verts, faces)."""
    u = np.linspace(0, 2 * np.pi, n_u)
    v = np.linspace(0, np.pi, n_v)
    uu, vv = np.meshgrid(u, v)

    x = cx + radius * np.cos(uu) * np.sin(vv)
    y = cy + radius * np.sin(uu) * np.sin(vv)
    z = cz + radius * np.cos(vv)
    verts = np.column_stack([x.ravel(), y.ravel(), z.ravel()])

    faces = []
    for j in range(n_v - 1):
        for i in range(n_u - 1):
            a = j * n_u + i
            b = a + 1
            c = a + n_u
            d = c + 1
            faces.append([a, b, d])
            faces.append([a, d, c])

    return verts, np.array(faces, dtype=np.int32)


def _glow_traces(center, base_radius, color):
    """
    Three concentric smooth spheres around `center`, with decreasing
    opacity outward — a soft volumetric halo. Built from clean sphere
    primitives, not mesh fragments, so it always renders smoothly
    regardless of the underlying bracket mesh resolution.
    """
    if center is None:
        return []

    traces = []
    layers = [
        (base_radius * 0.55, 0.55),
        (base_radius * 1.00, 0.26),
        (base_radius * 1.60, 0.10),
    ]
    for radius, opacity in layers:
        verts, faces = _uv_sphere(center[0], center[1], center[2], radius)
        traces.append(go.Mesh3d(
            x=verts[:, 0], y=verts[:, 1], z=verts[:, 2],
            i=faces[:, 0], j=faces[:, 1], k=faces[:, 2],
            color=color,
            opacity=opacity,
            flatshading=False,
            lighting=dict(ambient=1.0, diffuse=0.0, specular=0.0),
            hoverinfo="skip", showscale=False,
            name="glow",
        ))
    return traces


# ─────────────────────────────────────────────────────────────────
# Camera presets
# ─────────────────────────────────────────────────────────────────
def _camera(bracket, region_id):
    b = bracket["bounds"]
    L, W, H = b["L"], b["W"], b["H"]

    if region_id is None or region_id not in bracket["regions"]:
        return dict(
            eye=dict(x=1.7, y=-1.9, z=1.3),
            center=dict(x=0, y=0, z=0),
            up=dict(x=0, y=0, z=1),
        )

    reg = bracket["regions"][region_id]
    ctr = reg["center"] if reg["center"] is not None else np.array([L / 2, W / 2, H / 2])
    cx = ctr[0] / L - 0.5
    cy = ctr[1] / W - 0.5
    cz = ctr[2] / H - 0.5

    return dict(
        eye=dict(x=1.1, y=-1.4, z=1.0),
        center=dict(x=cx, y=cy, z=cz),
        up=dict(x=0, y=0, z=1),
    )


# ─────────────────────────────────────────────────────────────────
# Feature-edge silhouette — only edges where two faces meet at a
# sharp angle (real CAD-style edges), instead of every triangulation
# diagonal. This is what keeps the surface looking clean rather than
# covered in a mesh of random lines.
# ─────────────────────────────────────────────────────────────────
def _feature_edges(v, f, angle_deg=28, max_edges=2200):
    # Face normals
    p0, p1, p2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    normals = np.cross(p1 - p0, p2 - p0)
    norm_len = np.linalg.norm(normals, axis=1, keepdims=True)
    norm_len[norm_len == 0] = 1e-9
    normals = normals / norm_len

    edge_map = {}
    for face_idx, tri in enumerate(f):
        for a, b in [(tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])]:
            key = (a, b) if a < b else (b, a)
            edge_map.setdefault(key, []).append(face_idx)

    cos_thresh = np.cos(np.radians(angle_deg))
    sharp = []
    for (a, b), faces_sharing in edge_map.items():
        if len(faces_sharing) == 1:
            sharp.append((a, b))            # boundary edge (hole rim, outer edge)
            continue
        if len(faces_sharing) == 2:
            n1, n2 = normals[faces_sharing[0]], normals[faces_sharing[1]]
            if np.dot(n1, n2) < cos_thresh:
                sharp.append((a, b))         # sharp crease

    if len(sharp) > max_edges:
        rng = np.random.default_rng(7)
        idx = rng.choice(len(sharp), max_edges, replace=False)
        sharp = [sharp[i] for i in idx]

    ex, ey, ez = [], [], []
    for a, b in sharp:
        ex += [v[a, 0], v[b, 0], None]
        ey += [v[a, 1], v[b, 1], None]
        ez += [v[a, 2], v[b, 2], None]

    return go.Scatter3d(
        x=ex, y=ey, z=ez,
        mode="lines",
        line=dict(color=COLOR_EDGE, width=1.4),
        opacity=0.55,
        hoverinfo="skip",
        showlegend=False,
    )


# ─────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────
def render_bracket(params, title="Bracket", highlight_region=None, height=520):
    """
    Build and render the L-bracket as a Plotly figure.
    """
    bracket = build_bracket(params)
    v = bracket["vertices"]
    f = bracket["faces"]

    traces = []

    # ── Base mesh — smooth shaded, no facet look ───────────────────
    traces.append(go.Mesh3d(
        x=v[:, 0], y=v[:, 1], z=v[:, 2],
        i=f[:, 0], j=f[:, 1], k=f[:, 2],
        color=COLOR_BODY,
        opacity=1.0,
        flatshading=False,
        lighting=dict(
            ambient=0.40,
            diffuse=0.82,
            specular=0.45,
            roughness=0.32,
            fresnel=0.20,
        ),
        lightposition=dict(x=200, y=-200, z=350),
        hoverinfo="skip",
        showscale=False,
        name="body",
    ))

    # ── Feature-edge overlay (clean silhouette, not mesh clutter) ──
    traces.append(_feature_edges(v, f))

    # ── Glow halo ────────────────────────────────────────────────
    if highlight_region and highlight_region in bracket["regions"]:
        category   = REGION_CATEGORY.get(highlight_region, "stress")
        glow_color = GLOW_PALETTE[category]["color"]
        glow_label = GLOW_PALETTE[category]["label"]
        reg = bracket["regions"][highlight_region]
        ctr = reg["center"]
        radius = reg.get("radius", 12)

        traces.extend(_glow_traces(ctr, radius, glow_color))

        if ctr is not None:
            traces.append(go.Scatter3d(
                x=[ctr[0]], y=[ctr[1]], z=[ctr[2] + radius + 4],
                mode="markers+text",
                marker=dict(
                    size=6, color=glow_color, symbol="diamond",
                    line=dict(color="white", width=1)
                ),
                text=[f"  {glow_label}"],
                textfont=dict(color="#e6edf3", size=11,
                              family="Inter, ui-monospace, sans-serif"),
                textposition="top right",
                hoverinfo="skip",
                showlegend=False,
            ))

    # ── Layout ────────────────────────────────────────────────────
    scene_bg = dict(
        backgroundcolor=COLOR_BG,
        gridcolor="#1c2333",
        showgrid=False,
        zeroline=False,
        showticklabels=False,
        showspikes=False,
    )

    fig = go.Figure(data=traces)
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(color="#c9d1d9", size=14,
                      family="Inter, ui-monospace, sans-serif"),
            x=0.02, y=0.97,
        ),
        paper_bgcolor=COLOR_BG,
        plot_bgcolor=COLOR_BG,
        scene=dict(
            xaxis=dict(**scene_bg, title=""),
            yaxis=dict(**scene_bg, title=""),
            zaxis=dict(**scene_bg, title=""),
            bgcolor=COLOR_BG,
            aspectmode="data",
            camera=_camera(bracket, highlight_region),
            dragmode="orbit",
        ),
        margin=dict(l=0, r=0, t=30, b=0),
        height=height,
        showlegend=False,
    )
    return fig
