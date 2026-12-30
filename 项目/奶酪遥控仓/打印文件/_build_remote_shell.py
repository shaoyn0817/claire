"""Cheese remote trough: shallow spherical dimples matching the tissue box.

Tissue holes are never through-holes. Depth is ~4.6 mm on ~6.5 mm walls.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh

OUT_STL = Path(__file__).resolve().parent / "奶酪遥控敞口壳.stl"

L = 189.0
H = 100.5
W = 70.0
WALL_TEX = 6.5
WALL_GLUE = 3.0
HOLE_DEPTH = 4.6
SPHERE_SUBDIV = 4


def sphere_for_cap(radius_on_face: float, depth: float) -> float:
    # spherical cap: r^2 = 2*R*d - d^2  => R = (r^2 + d^2) / (2d)
    return (radius_on_face**2 + depth**2) / (2.0 * depth)


def cut_sphere(center, face_radius, depth=HOLE_DEPTH) -> trimesh.Trimesh:
    R = sphere_for_cap(face_radius, depth)
    sph = trimesh.creation.icosphere(subdivisions=SPHERE_SUBDIV, radius=R)
    sph.apply_translation(center)
    return sph


def build_shell() -> trimesh.Trimesh:
    outer = trimesh.creation.box(extents=(L, W, H))
    outer.apply_translation((L / 2.0, W / 2.0, H / 2.0))

    inner_l = L - 2.0 * WALL_TEX
    inner_w = W - WALL_GLUE - WALL_TEX
    inner_h = H - WALL_TEX + 10.0
    inner = trimesh.creation.box(extents=(inner_l, inner_w, inner_h))
    inner.apply_translation(
        (L / 2.0, WALL_GLUE + inner_w / 2.0, WALL_TEX + inner_h / 2.0)
    )
    shell = trimesh.boolean.difference([outer, inner], engine="manifold")
    if shell is None:
        raise RuntimeError("cavity boolean failed")
    return shell


# Front face y=W, same 189 x 100.5 as tissue long side.
# Coordinates: (x, z, face_radius). Layout follows tissue Y+ rhythm:
# few holes, mixed sizes, some biting edges, lots of calm yellow.
FRONT_HOLES = [
    (50.6, 36.2, 16.4),
    (130.2, 57.8, 14.6),
    (31.8, 88.5, 12.2),
    (147.8, 14.8, 11.0),
    (93.0, 86.8, 8.6),
    (96.5, 4.2, 8.4),  # bottom bite
    (3.2, 42.0, 10.2),  # left bite
    (185.6, 68.5, 9.6),  # right bite
    (186.0, 18.0, 7.4),
    (4.0, 8.5, 6.8),
]

# Left / right ends: 70 mm wide, sparse like tissue short side.
LEFT_HOLES = [
    (34.0, 46.0, 14.2),
    (12.5, 78.0, 8.4),
    (58.5, 24.0, 10.0),
    (36.0, 5.0, 8.0),
    (8.0, 18.0, 7.2),
    (62.0, 88.0, 7.6),
]
RIGHT_HOLES = [
    (32.0, 54.0, 13.4),
    (54.0, 80.0, 8.2),
    (11.0, 30.0, 10.6),
    (40.0, 6.5, 7.6),
    (60.0, 42.0, 7.0),
    (18.0, 90.0, 6.8),
]

# Outer bottom, visible from below / side.
BOTTOM_HOLES = [
    (38.0, 34.0, 12.0),
    (92.0, 22.0, 9.2),
    (148.0, 46.0, 11.0),
    (68.0, 56.0, 8.0),
    (122.0, 12.0, 7.4),
    (18.0, 16.0, 8.2),
    (170.0, 28.0, 7.0),
    (110.0, 60.0, 6.6),
]


def apply_holes(shell: trimesh.Trimesh) -> trimesh.Trimesh:
    cutters = []
    d = HOLE_DEPTH

    for x, z, r in FRONT_HOLES:
        R = sphere_for_cap(r, d)
        # center sits outside the front plane by (R - d)
        cutters.append(cut_sphere((x, W + (R - d), z), r, d))

    for y, z, r in LEFT_HOLES:
        R = sphere_for_cap(r, d)
        cutters.append(cut_sphere((0.0 - (R - d), y, z), r, d))

    for y, z, r in RIGHT_HOLES:
        R = sphere_for_cap(r, d)
        cutters.append(cut_sphere((L + (R - d), y, z), r, d))

    for x, y, r in BOTTOM_HOLES:
        R = sphere_for_cap(r, d)
        cutters.append(cut_sphere((x, y, 0.0 - (R - d)), r, d))

    print("cutters", len(cutters))
    for i, cutter in enumerate(cutters, 1):
        shell = trimesh.boolean.difference([shell, cutter], engine="manifold")
        if shell is None:
            raise RuntimeError(f"hole boolean failed at {i}")
        print(f"  hole {i}/{len(cutters)} faces={len(shell.faces)}")
    return shell


def chamfer_box(origin, extents) -> trimesh.Trimesh:
    box = trimesh.creation.box(extents=extents)
    box.apply_translation(origin)
    return box


def soften_outer_edges(shell: trimesh.Trimesh) -> trimesh.Trimesh:
    """Chamfer the top lip and front vertical corners so they do not scrape."""
    c = 1.6
    cutters = []
    # top outer rim: four long wedges approximated by thin rotated boxes
    # front top edge along X at y=W, z=H
    for y, z, axis in (
        (W, H, "x"),
        (0.0, H, "x"),
        (W, 0.0, "x"),
    ):
        cutter = trimesh.creation.box(extents=(L + 4.0, c * 2.2, c * 2.2))
        rot = trimesh.transformations.rotation_matrix(np.deg2rad(45), [1, 0, 0])
        cutter.apply_transform(rot)
        cutter.apply_translation((L / 2.0, y, z))
        cutters.append(cutter)
    # left/right top edges along Y
    for x in (0.0, L):
        cutter = trimesh.creation.box(extents=(c * 2.2, W + 4.0, c * 2.2))
        rot = trimesh.transformations.rotation_matrix(np.deg2rad(45), [0, 1, 0])
        cutter.apply_transform(rot)
        cutter.apply_translation((x, W / 2.0, H))
        cutters.append(cutter)
    # front vertical corners
    for x in (0.0, L):
        cutter = trimesh.creation.box(extents=(c * 2.2, c * 2.2, H + 4.0))
        rot = trimesh.transformations.rotation_matrix(np.deg2rad(45), [0, 0, 1])
        cutter.apply_transform(rot)
        cutter.apply_translation((x, W, H / 2.0))
        cutters.append(cutter)
    for cutter in cutters:
        shell = trimesh.boolean.difference([shell, cutter], engine="manifold")
        if shell is None:
            raise RuntimeError("chamfer failed")
    return shell


def main() -> None:
    print("build shell")
    shell = build_shell()
    print("shell faces", len(shell.faces), "bounds", shell.bounds.round(2).tolist())
    shell = apply_holes(shell)
    shell = soften_outer_edges(shell)
    shell.merge_vertices()
    shell.remove_unreferenced_vertices()
    shell.fix_normals()
    print(
        "final watertight",
        shell.is_watertight,
        "faces",
        len(shell.faces),
        "bounds",
        shell.bounds.round(2).tolist(),
    )
    # remaining wall: front dimple floor should stay above inner wall
    inner_front = W - WALL_TEX
    front_band = shell.vertices[
        (shell.vertices[:, 1] > inner_front - 0.3)
        & (shell.vertices[:, 1] < W - 0.2)
        & (shell.vertices[:, 0] > WALL_TEX)
        & (shell.vertices[:, 0] < L - WALL_TEX)
        & (shell.vertices[:, 2] > WALL_TEX)
        & (shell.vertices[:, 2] < H - 1.0)
    ]
    if len(front_band):
        print(
            "front dimple y min",
            float(front_band[:, 1].min()),
            "inner wall",
            inner_front,
            "remain",
            float(front_band[:, 1].min() - inner_front),
        )
    shell.export(OUT_STL)
    print("wrote", OUT_STL)


if __name__ == "__main__":
    main()
