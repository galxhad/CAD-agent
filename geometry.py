import numpy as np
from scipy.spatial import Delaunay


# ─────────────────────────────────────────────────────────────────
# Low-level mesh helpers
# ─────────────────────────────────────────────────────────────────

def _triangulate_panel_with_holes(x0, x1, y0, y1, holes, nx=70, ny=40):
    """
    Build a smooth triangulated panel with true circular holes.

    Unlike a plain grid (which produces stair-stepped hole edges), this
    places explicit points along each hole boundary plus a transition
    ring, runs a real Delaunay triangulation over the combined point
    set, and then removes any triangle whose centroid falls inside a
    hole. Because the hole boundary itself is made of real circle
    points, the resulting cut is a smooth circle rather than a jagged
    approximation.

    Returns (verts2d, faces).
    """
    pts = []

    # Rectangle boundary — fine perimeter sampling keeps outer edges crisp
    n_edge_x = max(int(nx), 8)
    n_edge_y = max(int(ny), 8)
    top    = np.column_stack([np.linspace(x0, x1, n_edge_x), np.full(n_edge_x, y1)])
    bottom = np.column_stack([np.linspace(x0, x1, n_edge_x), np.full(n_edge_x, y0)])
    left   = np.column_stack([np.full(n_edge_y, x0), np.linspace(y0, y1, n_edge_y)])
    right  = np.column_stack([np.full(n_edge_y, x1), np.linspace(y0, y1, n_edge_y)])
    pts.extend([top, bottom, left, right])

    # Interior grid, skipping anything close to a hole (avoids skinny triangles)
    xs = np.linspace(x0, x1, nx)
    ys = np.linspace(y0, y1, ny)
    gx, gy = np.meshgrid(xs, ys)
    grid = np.column_stack([gx.ravel(), gy.ravel()])

    def near_any_hole(p, margin=1.35):
        for (hx, hy, hr) in holes:
            if (p[0] - hx) ** 2 + (p[1] - hy) ** 2 < (hr * margin) ** 2:
                return True
        return False

    if holes:
        keep = np.array([not near_any_hole(p) for p in grid])
        grid = grid[keep]
    pts.append(grid)

    # Two concentric rings per hole: exact boundary + transition ring.
    # The transition ring gives Delaunay clean material to build smooth
    # triangles between the circular cut and the coarser interior grid.
    n_ring = 56
    for (hx, hy, hr) in holes:
        t = np.linspace(0, 2 * np.pi, n_ring, endpoint=False)
        inner = np.column_stack([hx + hr * np.cos(t), hy + hr * np.sin(t)])
        outer = np.column_stack([hx + hr * 1.35 * np.cos(t), hy + hr * 1.35 * np.sin(t)])
        pts.extend([inner, outer])

    verts = np.vstack(pts)
    # de-duplicate coincident points (corners shared by edges)
    verts = np.unique(np.round(verts, 6), axis=0)

    tri = Delaunay(verts)
    tris = tri.simplices

    # Drop triangles whose centroid lies inside any hole
    centroids = verts[tris].mean(axis=1)
    inside_hole = np.zeros(len(tris), dtype=bool)
    for (hx, hy, hr) in holes:
        d2 = (centroids[:, 0] - hx) ** 2 + (centroids[:, 1] - hy) ** 2
        inside_hole |= d2 < (hr * 0.98) ** 2
    tris = tris[~inside_hole]

    # Ensure consistent winding (counter-clockwise in XY) for correct normals
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    cross = (v1[:, 0] - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - \
            (v1[:, 1] - v0[:, 1]) * (v2[:, 0] - v0[:, 0])
    tris[cross < 0] = tris[cross < 0][:, [0, 2, 1]]

    return verts, tris.astype(np.int32)


def _extrude_panel(verts2d, tris, z0, z1, plane="xy"):
    """
    Extrude a 2D triangulated panel between z0 and z1.
      plane="xy"  → panel in XY, extrude along Z  (z0/z1 are Z values)
      plane="xz"  → panel in XZ, extrude along Y  (z0/z1 are Y values)
    Returns (verts3d, faces).
    """
    n = len(verts2d)
    if plane == "xy":
        bottom = np.column_stack([verts2d, np.full(n, z0)])
        top    = np.column_stack([verts2d, np.full(n, z1)])
    else:  # xz — verts2d[:,0]=X, verts2d[:,1]=Z
        bottom = np.column_stack([verts2d[:, 0], np.full(n, z0), verts2d[:, 1]])
        top    = np.column_stack([verts2d[:, 0], np.full(n, z1), verts2d[:, 1]])

    verts     = np.vstack([bottom, top])
    faces_bot = tris[:, [0, 2, 1]]   # reversed winding → outward normal downward
    faces_top = tris + n
    return verts, np.vstack([faces_bot, faces_top])


def _cylinder_wall(cx, cy, r, z0, z1, n=64, axis="z"):
    """
    Hollow cylinder wall mesh for a through-hole.
    axis="z" → cylinder along Z (horizontal-flange holes)
    axis="y" → cylinder along Y (vertical-flange holes)
    cx, cy are the hole centre in the remaining two axes.
    """
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    cos_t, sin_t = np.cos(t), np.sin(t)

    if axis == "z":
        ring_bot = np.column_stack([cx + r * cos_t, cy + r * sin_t, np.full(n, z0)])
        ring_top = np.column_stack([cx + r * cos_t, cy + r * sin_t, np.full(n, z1)])
    else:  # y
        ring_bot = np.column_stack([cx + r * cos_t, np.full(n, z0), cy + r * sin_t])
        ring_top = np.column_stack([cx + r * cos_t, np.full(n, z1), cy + r * sin_t])

    verts = np.vstack([ring_bot, ring_top])
    faces = []
    for i in range(n):
        a, b = i, (i + 1) % n
        c, d = a + n, b + n
        faces.append([a, c, b])   # inward-facing winding
        faces.append([b, c, d])
    return verts, np.array(faces, dtype=np.int32)


def _rect_side_walls(x0, x1, y0, y1, z0, z1, plane="xy"):
    """
    Four side-wall quads around a rectangle, for the outer edge of a flange.
    plane="xy" → walls connect (x0..x1, y0..y1) at z0 to z1.
    plane="xz" → walls around an XZ rectangle, extruded in Y from z0 to z1.
    """
    if plane == "xy":
        corners = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
    else:  # xz extruded in Y
        corners = [
            (x0, z0, y0), (x1, z0, y0), (x1, z0, y1), (x0, z0, y1),
            (x0, z1, y0), (x1, z1, y0), (x1, z1, y1), (x0, z1, y1),
        ]
    v = np.array(corners, dtype=float)
    # 4 side quads (each as 2 triangles): bottom, right, top, left
    sides = [(0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
    faces = []
    for a, b, c, d in sides:
        faces.append([a, b, c])
        faces.append([a, c, d])
    return v, np.array(faces, dtype=np.int32)


# ─────────────────────────────────────────────────────────────────
# Main bracket builder
# ─────────────────────────────────────────────────────────────────

def build_bracket(params):
    """
    Build a procedural L-shaped aerospace mounting bracket.

    Geometry:
      • Horizontal flange (base plate) in XY, extruded along Z
      • Vertical flange (wall) in XZ, extruded along Y
      • Triangular gusset / web connecting the two flanges
      • Two through-holes per flange (cylinder walls)
      • Optional lightening pocket in gusset (params["pocket"] = True)

    Returns:
      dict with keys:
        vertices  (N, 3) float array
        faces     (M, 3) int   array   (all offsets applied)
        regions   dict[region_id] → {mask: [face indices], center: xyz, radius: float}
        bounds    {L, W, H, t}
        params    the input params dict
    """
    p       = params
    L       = float(p["web_width"])          # overall X length
    W       = 50.0                            # depth in Y
    H       = 55.0                            # height of vertical flange in Z
    t       = float(p["thickness"])           # plate thickness
    ed      = float(p["hole_edge_distance"])  # hole centre distance from edge
    hole_r  = 4.0                             # hole radius (fixed)
    pocket  = p.get("pocket", False)
    gusset_size = min(L * 0.45, H * 0.70)

    all_verts = []
    all_faces = []

    # Region registry — filled as geometry is added
    regions = {
        "corner":          {"mask": [], "center": None, "radius": 10},
        "hole_edge":       {"mask": [], "center": None, "radius": 14},
        "web":             {"mask": [], "center": None, "radius": 18},
        "vertical_holes":  {"mask": [], "center": None, "radius": 14},
    }

    def add(verts, faces, region=None):
        """Append a mesh component, track face indices per region."""
        vert_offset = sum(len(v) for v in all_verts)
        all_verts.append(verts)
        shifted = faces + vert_offset
        all_faces.append(shifted)
        if region:
            face_start = sum(len(f) for f in all_faces[:-1])
            idx = list(range(face_start, face_start + len(faces)))
            regions[region]["mask"].extend(idx)

    # ── 1. Horizontal flange ──────────────────────────────────────
    holes_h = [(ed, W / 2, hole_r), (L - ed, W / 2, hole_r)]
    v2d, tris = _triangulate_panel_with_holes(0, L, 0, W, holes_h, nx=64, ny=34)
    v3d, f3d  = _extrude_panel(v2d, tris, 0.0, t, plane="xy")
    add(v3d, f3d)

    # Outer side walls for horizontal flange (so it looks solid from the side)
    sw_v, sw_f = _rect_side_walls(0, L, 0, W, 0, t, plane="xy")
    add(sw_v, sw_f)

    # Cylinder walls for horizontal holes
    for (hx, hy, hr) in holes_h:
        cv, cf = _cylinder_wall(hx, hy, hr, 0.0, t, n=64, axis="z")
        add(cv, cf, region="hole_edge")
    regions["hole_edge"]["center"] = np.array([holes_h[0][0], holes_h[0][1], t / 2])

    # ── 2. Vertical flange ────────────────────────────────────────
    holes_v = [(ed, H - ed, hole_r), (L - ed, H - ed, hole_r)]
    v2d, tris = _triangulate_panel_with_holes(0, L, 0, H, holes_v, nx=64, ny=38)
    v3d, f3d  = _extrude_panel(v2d, tris, 0.0, t, plane="xz")
    add(v3d, f3d)

    # Outer side walls for vertical flange
    sw_v, sw_f = _rect_side_walls(0, L, 0, H, 0, t, plane="xz")
    add(sw_v, sw_f)

    # Cylinder walls for vertical holes
    for (hx, hz, hr) in holes_v:
        cv, cf = _cylinder_wall(hx, hz, hr, 0.0, t, n=64, axis="y")
        add(cv, cf, region="vertical_holes")
    regions["vertical_holes"]["center"] = np.array([holes_v[0][0], t / 2, holes_v[0][1]])

    # ── 3. Gusset / web ──────────────────────────────────────────
    gusset_thick = t * 0.85
    gusset_y     = (W - gusset_thick) / 2

    if pocket:
        # Triangular gusset with a central cut-out (lightening pocket)
        outer = np.array([[t, t], [gusset_size, t], [t, gusset_size]])
        cen   = outer.mean(axis=0)
        v_list = np.vstack([outer, cen.reshape(1, 2)])   # 4 vertices
        # 3 triangles around the border; skip central triangle → open pocket
        pocket_tris = np.array([[0, 1, 3], [1, 2, 3], [2, 0, 3]])
        # leave out one to create visual gap (simplistic pocket)
        pocket_tris = pocket_tris[:2]
        v3d, f3d = _extrude_panel(v_list, pocket_tris,
                                   gusset_y, gusset_y + gusset_thick, plane="xz")
    else:
        outer = np.array([[t, t], [gusset_size, t], [t, gusset_size]])
        tris  = np.array([[0, 1, 2]])
        v3d, f3d = _extrude_panel(outer, tris,
                                   gusset_y, gusset_y + gusset_thick, plane="xz")

    add(v3d, f3d, region="web")
    regions["web"]["center"] = np.array([gusset_size / 3.0, W / 2, gusset_size / 3.0])

    # ── 4. Tag corner region (post-hoc from full mesh) ──────────
    vertices_concat = np.vstack(all_verts)
    faces_concat    = np.vstack(all_faces)

    centroids = vertices_concat[faces_concat].mean(axis=1)  # (M, 3)
    fr = max(p.get("fillet_radius", 0), 0.01)
    corner_threshold_z = max(fr * 2.0, 3.0)

    corner_mask = np.where(
        (centroids[:, 2] < corner_threshold_z) &
        (centroids[:, 1] < t + 1.0) &
        (centroids[:, 0] > L * 0.08) & (centroids[:, 0] < L * 0.92)
    )[0]
    regions["corner"]["mask"]   = corner_mask.tolist()
    regions["corner"]["center"] = np.array([L / 2, t / 2, t])

    return {
        "vertices": vertices_concat,
        "faces":    faces_concat,
        "regions":  regions,
        "bounds":   {"L": L, "W": W, "H": H, "t": t},
        "params":   p,
    }
