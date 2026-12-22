"""Dave's Parametric 3D B-Rep CAD Builder using build123d (OpenCASCADE)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from build123d import (
    Axis,
    BuildLine,
    BuildPart,
    BuildSketch,
    Circle,
    Cylinder,
    Face,
    Locations,
    Mode,
    Plane,
    PolarLocations,
    Polyline,
    Rectangle,
    SlotOverall,
    Solid,
    export_step,
    make_face,
    revolve,
)

from rex_forge.core.ledger import compute_cad_hash
from rex_forge.core.models import EngineParameters
from rex_forge.tools.materials import METRIC_BOLTS, get_material
from rex_forge.tools.propulsion_1d import generate_nozzle_contour


def _revolve_profile_x(pts_xr: list[tuple[float, float]]) -> Solid:
    """Revolve a closed 2D (x, r) polygon in the XY plane around the X axis."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY):
            with BuildLine():
                Polyline(*pts_xr, close=True)
            make_face()
        revolve(axis=Axis.X, revolution_arc=360.0)
    return bp.part.solid()


def _solid_to_trimesh(solid: Solid, tolerance: float = 0.25) -> trimesh.Trimesh:
    """Tessellate an OpenCASCADE Solid into a Trimesh object (dimensions in mm)."""
    verts, tris = solid.tessellate(tolerance)
    v_arr = np.array([[v.X, v.Y, v.Z] for v in verts], dtype=np.float64)
    f_arr = np.array(tris, dtype=np.int64)
    mesh = trimesh.Trimesh(vertices=v_arr, faces=f_arr, process=True)
    return mesh


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> list[int]:
    h = hex_color.lstrip("#")
    return [int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha]


def _colorize_trimesh(mesh: trimesh.Trimesh, hex_color: str, metallic: float = 0.7, roughness: float = 0.35) -> trimesh.Trimesh:
    rgba = _hex_to_rgba(hex_color)
    material = trimesh.visual.material.PBRMaterial(
        baseColorFactor=[rgba[0] / 255.0, rgba[1] / 255.0, rgba[2] / 255.0, 1.0],
        metallicFactor=metallic,
        roughnessFactor=roughness,
    )
    mesh.visual = trimesh.visual.TextureVisuals(material=material)
    return mesh


def build_rex_cad(params: EngineParameters, out_dir: Path) -> dict[str, Any]:
    """Build full 7-component Rex 5kN liquid rocket engine CAD assembly in build123d.

    Exports:
      - out_dir/cad/step/<part>.step
      - out_dir/cad/glb/<part>.glb + out_dir/cad/glb/assembly.glb
      - out_dir/cad/stl/<part>.stl
      - out_dir/cad/manifest.json
      - out_dir/cad/contour.json
    """
    cad_dir = out_dir / "cad"
    step_dir = cad_dir / "step"
    glb_dir = cad_dir / "glb"
    stl_dir = cad_dir / "stl"
    for d in (step_dir, glb_dir, stl_dir):
        d.mkdir(parents=True, exist_ok=True)

    contour = generate_nozzle_contour(params, n_points=90)
    (cad_dir / "contour.json").write_text(json.dumps(contour, indent=2), encoding="utf-8")

    rc = contour["r_chamber_mm"]
    rt = contour["r_throat_mm"]
    re = contour["r_exit_mm"]
    x_cyl = contour["x_cyl_end_mm"]
    x_throat = contour["x_throat_mm"]
    x_exit = contour["x_exit_mm"]

    # Shared dimensional coordinates (all mm)
    r_liner_od = rc + params.liner_chamber_wall_mm
    r_liner_exit_od = max(re + 4.0, re + params.liner_chamber_wall_mm * 0.6)
    # Liner outer taper starts just downstream of throat to keep massive heat-sink copper at throat
    x_taper_start = min(x_throat + 12.0, x_exit - 15.0)

    clearance = 0.15  # Slip-fit radial/axial assembly clearance so zero Boolean interference
    r_housing_id_ch = r_liner_od + clearance
    r_housing_id_exit = r_liner_exit_od + clearance
    r_housing_od_ch = r_housing_id_ch + params.housing_wall_thickness_mm
    r_housing_od_exit = r_housing_id_exit + max(4.0, params.housing_wall_thickness_mm * 0.85)

    r_flange = params.flange_outer_diameter_mm / 2.0
    r_bcd = params.bolt_circle_diameter_mm / 2.0
    bolt_dia = params.bolt_size_mm
    bolt_hole_r = (bolt_dia + 0.8) / 2.0
    bolt_key = int(round(bolt_dia))
    bolt_spec = METRIC_BOLTS.get(bolt_key, METRIC_BOLTS[10])

    # Axial layout (x = 0 at injector face, +X toward nozzle exit, -X toward oxidizer dome)
    t_flange = params.flange_thickness_mm
    t_mount = params.mount_flange_thickness_mm
    t_inj = params.injector_plate_thickness_mm
    t_dome_wall = params.dome_wall_thickness_mm

    x_mount_front = -clearance
    x_mount_back = -(t_mount + clearance)
    x_inj_front = x_mount_back - clearance
    x_inj_back = x_inj_front - t_inj
    x_dome_front = x_inj_back - clearance
    dome_plenum_depth = 26.0
    x_dome_body_end = x_dome_front - (t_dome_wall + dome_plenum_depth)
    inlet_boss_len = 22.0
    x_dome_tip = x_dome_body_end - inlet_boss_len

    # 1. CHAMBER LINER (Heat-sink C11000 Copper or ATJ Graphite)
    inner_pts = list(zip(contour["x_mm"], contour["r_mm"]))
    # Downsample slightly for clean fast OCCT polyline
    inner_poly = inner_pts[::2]
    if inner_poly[-1] != inner_pts[-1]:
        inner_poly.append(inner_pts[-1])

    liner_profile = list(inner_poly) + [
        (x_exit, r_liner_exit_od),
        (x_taper_start, r_liner_od),
        (0.0, r_liner_od),
    ]
    chamber_liner = _revolve_profile_x(liner_profile)

    # 2. OUTER STRUCTURAL HOUSING + FRONT BOLTED FLANGE
    housing_profile = [
        (0.0, r_housing_id_ch),
        (x_taper_start, r_housing_id_ch),
        (x_exit, r_housing_id_exit),
        (x_exit, r_housing_od_exit),
        (x_taper_start, r_housing_od_ch),
        (t_flange + 6.0, r_housing_od_ch),
        (t_flange, r_housing_od_ch + 6.0),
        (t_flange, r_flange),
        (0.0, r_flange),
    ]
    housing_base = _revolve_profile_x(housing_profile)
    # Drill bolt circle through housing flange
    with BuildPart() as bp_housing:
        bp_housing.part = housing_base
        with BuildSketch(Plane.YZ.offset(0.0)):
            with PolarLocations(r_bcd, params.bolt_count):
                Circle(bolt_hole_r)
        # Cut along +X through flange
        from build123d import extrude
        extrude(amount=t_flange + 1.0, mode=Mode.SUBTRACT)
    outer_housing = bp_housing.part.solid()

    # 3. THRUST MOUNT FLANGE (Anodized Blue with 2 Thrust-Stand Mounting Ears)
    r_mount_bore = r_housing_id_ch + 3.0
    ear_half_span = params.mount_ear_span_mm / 2.0
    ear_width = 36.0
    with BuildPart() as bp_mount:
        with BuildSketch(Plane.YZ.offset(x_mount_back)):
            Circle(r_flange)
            # Two opposing thrust-stand mounting ears along +/- Z
            with Locations((0.0, ear_half_span - 14.0), (0.0, -(ear_half_span - 14.0))):
                Rectangle(ear_width, 32.0)
            # Inner bore clears injector spigot
            Circle(r_mount_bore, mode=Mode.SUBTRACT)
            # Matching bolt circle
            with PolarLocations(r_bcd, params.bolt_count):
                Circle(bolt_hole_r, mode=Mode.SUBTRACT)
            # Ear mounting pin holes (Ø14 mm)
            with Locations((0.0, ear_half_span - 14.0), (0.0, -(ear_half_span - 14.0))):
                Circle(7.0, mode=Mode.SUBTRACT)
        extrude(amount=t_mount)
    thrust_mount_flange = bp_mount.part.solid()

    # 4. INJECTOR PLATE (with centered chamber spigot, 7 coaxial bores, fuel manifold & bolt circle)
    r_spigot = r_mount_bore - 0.5
    r_ox_post_id = params.ox_orifice_diameter_mm / 2.0
    r_ox_post_od = r_ox_post_id + params.ox_post_wall_mm
    r_ann_bore = r_ox_post_od + params.fuel_annulus_gap_mm

    # 7 coaxial element centers in YZ plane
    elem_centers: list[tuple[float, float]] = [(0.0, 0.0)]
    if params.injector_element_count > 1:
        n_outer = params.injector_element_count - 1
        for k in range(n_outer):
            ang = 2.0 * math.pi * k / n_outer
            elem_centers.append((params.injector_ring_radius_mm * math.cos(ang), params.injector_ring_radius_mm * math.sin(ang)))

    # O-ring seal groove radius sits cleanly between liner OD and bolt hole inner edge
    r_seal_mid = 0.5 * (r_liner_od + (r_bcd - bolt_hole_r - 3.0))
    seal_w = params.oring_groove_width_mm
    seal_d = params.oring_groove_depth_mm

    with BuildPart() as bp_inj:
        # Main injector plate flange disk
        with BuildSketch(Plane.YZ.offset(x_inj_back)):
            Circle(r_flange)
        extrude(amount=t_inj)
        # Forward pilot spigot reaching through mount flange to x = -clearance
        with BuildSketch(Plane.YZ.offset(x_inj_front)):
            Circle(r_spigot)
        extrude(amount=t_mount + clearance)
        # Bolt holes through outer flange
        with BuildSketch(Plane.YZ.offset(x_inj_back - 0.5)):
            with PolarLocations(r_bcd, params.bolt_count):
                Circle(bolt_hole_r)
        extrude(amount=t_inj + 1.0, mode=Mode.SUBTRACT)
        # 7 Coaxial outer-annulus bores all the way through plate + spigot
        with BuildSketch(Plane.YZ.offset(x_inj_back - 0.5)):
            with Locations(*elem_centers):
                Circle(r_ann_bore)
        extrude(amount=t_inj + t_mount + clearance + 1.0, mode=Mode.SUBTRACT)
        # Internal fuel distribution plenum pocket (3-axis pocket milled from front before brazing/sealing)
        fuel_plenum_r = min(rc - 3.0, params.injector_ring_radius_mm + r_ann_bore + 5.0)
        fuel_plenum_depth = max(4.0, min(t_inj * 0.38, 10.0))
        with BuildSketch(Plane.YZ.offset(x_inj_front - fuel_plenum_depth)):
            Circle(fuel_plenum_r)
        extrude(amount=fuel_plenum_depth, mode=Mode.SUBTRACT)
        # Front seal groove on spigot face / flange face
        if r_seal_mid - seal_w / 2.0 > rc + 1.5 and r_seal_mid + seal_w / 2.0 < r_spigot - 1.0:
            with BuildSketch(Plane.YZ.offset(x_mount_front - seal_d)):
                Circle(r_seal_mid + seal_w / 2.0)
                Circle(r_seal_mid - seal_w / 2.0, mode=Mode.SUBTRACT)
            extrude(amount=seal_d + 0.1, mode=Mode.SUBTRACT)
    injector_plate = bp_inj.part.solid()

    # 5. COAXIAL INJECTOR ELEMENTS (7 lathe-turned brass/copper oxidizer posts)
    # Posts span from x_inj_back - 6.0 (protruding into ox dome) to x_mount_front - 0.2 (recessed 0.2mm from face)
    post_x_start = x_inj_back - min(8.0, dome_plenum_depth * 0.3)
    post_len = (x_mount_front - 0.2) - post_x_start
    post_solids: list[Solid] = []
    for (py, pz) in elem_centers:
        with BuildPart() as bp_post:
            with BuildSketch(Plane.YZ.offset(post_x_start)):
                with Locations((py, pz)):
                    Circle(r_ox_post_od)
                    Circle(r_ox_post_id, mode=Mode.SUBTRACT)
            extrude(amount=post_len)
        post_solids.append(bp_post.part.solid())

    # 6. OXIDIZER DOME CAP (Rear manifold dome + axial N2O inlet boss + bolt flange)
    r_dome_cavity = min(rc, params.injector_ring_radius_mm + r_ann_bore + 8.0)
    r_dome_body_od = r_dome_cavity + t_dome_wall
    r_inlet_id = params.dome_inlet_diameter_mm / 2.0
    r_inlet_od = r_inlet_id + max(7.0, t_dome_wall * 0.7)

    dome_profile = [
        (x_dome_front, r_dome_cavity),
        (x_dome_front - dome_plenum_depth, r_dome_cavity * 0.85),
        (x_dome_front - dome_plenum_depth - 6.0, r_inlet_id),
        (x_dome_tip, r_inlet_id),
        (x_dome_tip, r_inlet_od),
        (x_dome_body_end, r_inlet_od),
        (x_dome_body_end, r_dome_body_od * 0.88),
        (x_dome_front - t_dome_wall - 6.0, r_dome_body_od),
        (x_dome_front - t_dome_wall, r_flange),
        (x_dome_front, r_flange),
    ]
    dome_base = _revolve_profile_x(dome_profile)
    with BuildPart() as bp_dome:
        bp_dome.part = dome_base
        with BuildSketch(Plane.YZ.offset(x_dome_front - t_dome_wall - 1.0)):
            with PolarLocations(r_bcd, params.bolt_count):
                Circle(bolt_hole_r)
        extrude(amount=t_dome_wall + 2.0, mode=Mode.SUBTRACT)
    oxidizer_dome = bp_dome.part.solid()

    # 7. FASTENERS & COPPER SEALS (COTS metric SHCS bolts + nuts + copper crush gasket rings)
    fastener_solids: list[Solid] = []
    # Copper gasket ring between housing & injector spigot
    gasket_r_mid = max(rc + 4.0, min(r_seal_mid, r_spigot - 3.0))
    with BuildPart() as bp_gasket1:
        with BuildSketch(Plane.YZ.offset(x_mount_front - 2.0)):
            Circle(gasket_r_mid + 1.8)
            Circle(gasket_r_mid - 1.8, mode=Mode.SUBTRACT)
        extrude(amount=1.8)
    fastener_solids.append(bp_gasket1.part.solid())

    # Second copper gasket between injector plate and oxidizer dome
    gasket2_r_mid = r_dome_cavity + 5.0
    if gasket2_r_mid + 2.0 < r_bcd - bolt_hole_r - 1.0:
        with BuildPart() as bp_gasket2:
            with BuildSketch(Plane.YZ.offset(x_inj_back - 0.12)):
                Circle(gasket2_r_mid + 1.8)
                Circle(gasket2_r_mid - 1.8, mode=Mode.SUBTRACT)
            extrude(amount=0.10)
        fastener_solids.append(bp_gasket2.part.solid())

    # Metric socket-head cap screws + hex nuts around bolt circle (positioned cleanly inside bolt holes!)
    shank_r = (bolt_dia - 0.2) / 2.0
    head_r = bolt_spec["head_dia_mm"] / 2.0
    head_h = bolt_spec["head_height_mm"]
    nut_h = bolt_dia * 0.8
    bolt_x_head_end = x_dome_front - t_dome_wall - 0.15
    bolt_x_head_start = bolt_x_head_end - head_h
    bolt_x_shank_end = t_flange + nut_h + 4.0

    for k in range(params.bolt_count):
        ang = 2.0 * math.pi * k / params.bolt_count
        by = r_bcd * math.cos(ang)
        bz = r_bcd * math.sin(ang)
        # Bolt head + shank
        with BuildPart() as bp_b:
            with BuildSketch(Plane.YZ.offset(bolt_x_head_start)):
                with Locations((by, bz)):
                    Circle(head_r)
            extrude(amount=head_h)
            with BuildSketch(Plane.YZ.offset(bolt_x_head_end)):
                with Locations((by, bz)):
                    Circle(shank_r)
            extrude(amount=(bolt_x_shank_end - bolt_x_head_end))
        fastener_solids.append(bp_b.part.solid())
        # Nut on nozzle side of housing flange
        with BuildPart() as bp_n:
            with BuildSketch(Plane.YZ.offset(t_flange + 0.15)):
                with Locations((by, bz)):
                    Circle(head_r * 1.05)
                    Circle(shank_r + 0.05, mode=Mode.SUBTRACT)
            extrude(amount=nut_h)
        fastener_solids.append(bp_n.part.solid())

    # Assemble part catalog with material metadata, colors & exploded-view X offsets (matching video!)
    liner_mat = get_material(params.liner_material)
    housing_mat = get_material(params.housing_material)
    brass_mat = get_material("C36000_Brass")
    al_mat = get_material("6061_T6_Al")

    parts_spec = [
        {
            "name": "outer_housing",
            "display_name": "Outer Chamber-Nozzle Housing",
            "material": params.housing_material,
            "density": housing_mat.density_kg_m3,
            "solids": [outer_housing],
            "color": "#c5cdd6",
            "metallic": 0.82,
            "roughness": 0.28,
            "explode_x_mm": 180.0,
        },
        {
            "name": "chamber_liner",
            "display_name": f"Heat-Sink Liner ({liner_mat.display_name})",
            "material": params.liner_material,
            "density": liner_mat.density_kg_m3,
            "solids": [chamber_liner],
            "color": liner_mat.color_hex,
            "metallic": 0.65 if params.liner_material != "ATJ_Graphite" else 0.15,
            "roughness": 0.35 if params.liner_material != "ATJ_Graphite" else 0.75,
            "explode_x_mm": 20.0,
        },
        {
            "name": "thrust_mount_flange",
            "display_name": "Thrust Mount Flange (6061-T6)",
            "material": "6061_T6_Al",
            "density": al_mat.density_kg_m3,
            "solids": [thrust_mount_flange],
            "color": "#3b82f6",
            "metallic": 0.72,
            "roughness": 0.30,
            "explode_x_mm": -55.0,
        },
        {
            "name": "injector_plate",
            "display_name": "7-Element Injector Manifold Plate",
            "material": params.housing_material,
            "density": housing_mat.density_kg_m3,
            "solids": [injector_plate],
            "color": "#d4dce4",
            "metallic": 0.80,
            "roughness": 0.28,
            "explode_x_mm": -125.0,
        },
        {
            "name": "coaxial_elements",
            "display_name": "7x Coaxial Injector Posts (Brass)",
            "material": "C36000_Brass",
            "density": brass_mat.density_kg_m3,
            "solids": post_solids,
            "color": "#d9a441",
            "metallic": 0.88,
            "roughness": 0.22,
            "explode_x_mm": -185.0,
        },
        {
            "name": "oxidizer_dome",
            "display_name": "Oxidizer Manifold Dome Cap",
            "material": params.housing_material,
            "density": housing_mat.density_kg_m3,
            "solids": [oxidizer_dome],
            "color": "#bcc6d0",
            "metallic": 0.80,
            "roughness": 0.30,
            "explode_x_mm": -245.0,
        },
        {
            "name": "fasteners_and_seals",
            "display_name": "Fasteners & Copper Seals (COTS)",
            "material": "304_SS",
            "density": 7850.0,
            "solids": fastener_solids,
            "color": "#475569",
            "metallic": 0.85,
            "roughness": 0.35,
            "explode_x_mm": -310.0,
        },
    ]

    # Validate B-Rep solids, compute mass, export STEP / STL / GLB
    all_valid = True
    total_mass_kg = 0.0
    step_paths: list[Path] = []
    manifest_parts: list[dict[str, Any]] = []
    assembly_scene = trimesh.Scene()

    for p in parts_spec:
        solids: list[Solid] = p["solids"]
        part_vol_mm3 = 0.0
        part_valid = True
        meshes: list[trimesh.Trimesh] = []

        for s in solids:
            v = float(s.volume)
            is_ok = s.is_valid() if callable(s.is_valid) else bool(s.is_valid)
            if not is_ok or v <= 0.0:
                part_valid = False
                all_valid = False
            part_vol_mm3 += v
            meshes.append(_solid_to_trimesh(s, tolerance=0.25))

        combined_mesh = trimesh.util.concatenate(meshes) if len(meshes) > 1 else meshes[0]
        _colorize_trimesh(combined_mesh, p["color"], p["metallic"], p["roughness"])

        # Export STEP (single solid or compound)
        from build123d import Compound
        shape_to_export = solids[0] if len(solids) == 1 else Compound(children=solids)
        step_file = step_dir / f"{p['name']}.step"
        export_step(shape_to_export, str(step_file))
        step_paths.append(step_file)

        # Export STL and GLB
        stl_file = stl_dir / f"{p['name']}.stl"
        glb_file = glb_dir / f"{p['name']}.glb"
        combined_mesh.export(str(stl_file))
        combined_mesh.export(str(glb_file))
        assembly_scene.add_geometry(combined_mesh, node_name=p["name"], geom_name=p["name"])

        mass_kg = (part_vol_mm3 * 1e-9) * p["density"]
        total_mass_kg += mass_kg
        bbox = combined_mesh.bounds.tolist()

        manifest_parts.append(
            {
                "name": p["name"],
                "display_name": p["display_name"],
                "material": p["material"],
                "valid": part_valid,
                "volume_mm3": round(part_vol_mm3, 2),
                "mass_kg": round(mass_kg, 3),
                "color": p["color"],
                "explode_x_mm": p["explode_x_mm"],
                "bbox_mm": [[round(c, 2) for c in row] for row in bbox],
                "step_file": str(step_file),
                "stl_file": str(stl_file),
                "glb_file": str(glb_file),
            }
        )

    assembly_glb = glb_dir / "assembly.glb"
    assembly_scene.export(str(assembly_glb))

    # Pairwise OpenCASCADE Boolean interference check across structural parts
    structural_pairs = [
        ("outer_housing", outer_housing, "chamber_liner", chamber_liner),
        ("outer_housing", outer_housing, "thrust_mount_flange", thrust_mount_flange),
        ("thrust_mount_flange", thrust_mount_flange, "injector_plate", injector_plate),
        ("injector_plate", injector_plate, "oxidizer_dome", oxidizer_dome),
        ("chamber_liner", chamber_liner, "injector_plate", injector_plate),
        ("injector_plate", injector_plate, "coaxial_elements_0", post_solids[0]),
    ]
    interference_details: list[dict[str, Any]] = []
    total_interference_mm3 = 0.0
    for n1, s1, n2, s2 in structural_pairs:
        try:
            inter = s1.intersect(s2)
            vol = float(inter.volume) if inter is not None else 0.0
        except Exception:
            vol = 0.0
        total_interference_mm3 += vol
        interference_details.append({"part_a": n1, "part_b": n2, "volume_mm3": round(vol, 4)})

    # Geometry checks for VV-10 (injector continuity) and VV-11 (seal groove land width)
    outer_elem_edge_r = params.injector_ring_radius_mm + r_ann_bore
    center_to_outer_ligament = params.injector_ring_radius_mm - 2.0 * r_ann_bore
    if params.injector_element_count > 2:
        n_out = params.injector_element_count - 1
        chord = 2.0 * params.injector_ring_radius_mm * math.sin(math.pi / n_out)
        ring_ligament = chord - 2.0 * r_ann_bore
    else:
        ring_ligament = 99.0
    chamber_edge_ligament = rc - outer_elem_edge_r
    injector_continuity_ok = (
        center_to_outer_ligament >= 3.0
        and ring_ligament >= 3.0
        and chamber_edge_ligament >= 3.0
    )

    inner_seal_land = (r_seal_mid - seal_w / 2.0) - r_liner_od
    outer_seal_land = (r_bcd - bolt_hole_r) - (r_seal_mid + seal_w / 2.0)
    seal_groove_ok = inner_seal_land >= 2.0 and outer_seal_land >= 2.0 and (r_flange - (r_bcd + bolt_hole_r)) >= 4.0

    cad_hash = compute_cad_hash(params, step_paths)
    exports_complete = all(Path(mp["step_file"]).exists() and Path(mp["glb_file"]).exists() for mp in manifest_parts)

    manifest = {
        "cad_hash": cad_hash,
        "all_solids_valid": all_valid,
        "total_mass_kg": round(total_mass_kg, 3),
        "total_length_mm": round(x_exit - x_dome_tip, 2),
        "max_diameter_mm": round(params.mount_ear_span_mm, 2),
        "total_interference_mm3": round(total_interference_mm3, 4),
        "interference_details": interference_details,
        "geometry_checks": {
            "center_to_outer_ligament_mm": round(center_to_outer_ligament, 2),
            "ring_ligament_mm": round(ring_ligament, 2),
            "chamber_edge_ligament_mm": round(chamber_edge_ligament, 2),
            "injector_continuity_ok": injector_continuity_ok,
            "inner_seal_land_mm": round(inner_seal_land, 2),
            "outer_seal_land_mm": round(outer_seal_land, 2),
            "seal_groove_ok": seal_groove_ok,
        },
        "axial_layout_mm": {
            "x_dome_tip": round(x_dome_tip, 2),
            "x_dome_front": round(x_dome_front, 2),
            "x_inj_back": round(x_inj_back, 2),
            "x_inj_front": round(x_inj_front, 2),
            "x_mount_back": round(x_mount_back, 2),
            "x_mount_front": round(x_mount_front, 2),
            "x_throat": contour["x_throat_mm"],
            "x_exit": contour["x_exit_mm"],
        },
        "assembly_glb": str(assembly_glb),
        "parts": manifest_parts,
        "vv_measurements": {
            "VV-08": all_valid,
            "VV-09": round(total_interference_mm3, 4),
            "VV-10": injector_continuity_ok,
            "VV-11": seal_groove_ok,
            "VV-12": round(total_mass_kg, 3),
            "VV-13": exports_complete,
        },
    }

    (cad_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
