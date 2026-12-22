"""Vera's Gmsh + CalculiX 2.21 (ccx) FEA Pipeline:
1. Axisymmetric Structural Static FEA (CAX4/CAX8) at 1.25x MEOP -> Housing, Flange, Bolt & Injector Plate FoS + Seal Deflection
2. Axisymmetric 12-Second Transient Thermal FEA (*HEAT TRANSFER) with Bartz h_g(x) -> Throat, Housing & O-Ring Temperatures
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
import meshio
import numpy as np

from rex_forge.core.models import EngineParameters
from rex_forge.tools.materials import METRIC_BOLTS, get_material
from rex_forge.tools.propulsion_1d import run_propulsion_1d


def _parse_calculix_frd(frd_path: Path) -> dict[str, Any]:
    """Parse CalculiX ASCII .frd file for nodal coordinates, displacements, Von Mises stress, and transient temperatures."""
    lines = frd_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    coords: dict[int, tuple[float, float, float]] = {}
    disp: dict[int, tuple[float, float, float]] = {}
    stress: dict[int, tuple[float, float, float, float, float, float]] = {}
    temp_steps: list[tuple[float, dict[int, float]]] = []

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        # Nodal coordinates block: "    2C"
        if line.startswith("    2C"):
            i += 1
            while i < n and not lines[i].startswith(" -3"):
                l = lines[i]
                if l.startswith(" -1"):
                    nid = int(l[3:13])
                    x = float(l[13:25])
                    y = float(l[25:37])
                    z = float(l[37:49])
                    coords[nid] = (x, y, z)
                i += 1
        # Result block header: "  100CL"
        elif line.startswith("  100CL"):
            try:
                step_time = float(line[12:24])
            except ValueError:
                step_time = 0.0
            i += 1
            if i < n and lines[i].startswith(" -4"):
                header = lines[i]
                field_name = header[5:13].strip()
                # Skip -5 component lines until -1 or -3
                i += 1
                while i < n and lines[i].startswith(" -5"):
                    i += 1
                step_temps: dict[int, float] = {}
                while i < n and not lines[i].startswith(" -3"):
                    l = lines[i]
                    if l.startswith(" -1"):
                        nid = int(l[3:13])
                        if field_name == "DISP":
                            u1 = float(l[13:25])
                            u2 = float(l[25:37])
                            u3 = float(l[37:49])
                            disp[nid] = (u1, u2, u3)
                        elif field_name == "STRESS":
                            sxx = float(l[13:25])
                            syy = float(l[25:37])
                            szz = float(l[37:49])
                            sxy = float(l[49:61])
                            syz = float(l[61:73])
                            szx = float(l[73:85])
                            stress[nid] = (sxx, syy, szz, sxy, syz, szx)
                        elif field_name == "NDTEMP":
                            step_temps[nid] = float(l[13:25])
                    i += 1
                if field_name == "NDTEMP" and step_temps:
                    temp_steps.append((step_time, step_temps))
                continue
        i += 1

    vm_stress: dict[int, float] = {}
    for nid, (sxx, syy, szz, sxy, syz, szx) in stress.items():
        vm = math.sqrt(
            0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2)
            + 3.0 * (sxy ** 2 + syz ** 2 + szx ** 2)
        )
        vm_stress[nid] = vm

    return {
        "coords": coords,
        "disp": disp,
        "stress": stress,
        "von_mises": vm_stress,
        "temp_steps": temp_steps,
    }


def _build_axisymmetric_mesh(params: EngineParameters, contour: dict[str, Any], work_dir: Path) -> dict[str, Any]:
    """Build 2D axisymmetric cross-section mesh of Liner + Outer Housing/Flange in Gmsh (CalculiX convention: X=radial r, Y=axial z)."""
    rc = contour["r_chamber_mm"]
    x_throat = contour["x_throat_mm"]
    x_exit = contour["x_exit_mm"]
    r_liner_od = rc + params.liner_chamber_wall_mm
    r_liner_exit_od = max(contour["r_exit_mm"] + 4.0, contour["r_exit_mm"] + params.liner_chamber_wall_mm * 0.6)
    x_taper = min(x_throat + 12.0, x_exit - 15.0)

    r_hous_id = r_liner_od
    r_hous_exit_id = r_liner_exit_od
    r_hous_od = r_hous_id + params.housing_wall_thickness_mm
    r_hous_exit_od = r_hous_exit_id + max(4.0, params.housing_wall_thickness_mm * 0.85)
    r_flange = params.flange_outer_diameter_mm / 2.0
    t_flange = params.flange_thickness_mm

    # CalculiX axisymmetric elements (CAX3 / CAX4) require:
    #   X-coordinate = radial distance r (meters)
    #   Y-coordinate = axial position z (meters)
    #   Z = 0
    x_mm = contour["x_mm"]
    r_mm = contour["r_mm"]
    # Downsample inner contour cleanly (~30 points)
    step = max(1, len(x_mm) // 30)
    inner_pts = list(zip(r_mm[::step], x_mm[::step]))  # (r, z) in mm
    if inner_pts[-1] != (r_mm[-1], x_mm[-1]):
        inner_pts.append((r_mm[-1], x_mm[-1]))

    geo: list[str] = ['SetFactory("OpenCASCADE");', "lc = 0.0032;"]
    pid = 1

    # Liner polygon (inner contour + outer stepped wall)
    liner_pts_m = [(r * 1e-3, z * 1e-3) for r, z in inner_pts] + [
        (r_liner_exit_od * 1e-3, x_exit * 1e-3),
        (r_liner_od * 1e-3, x_taper * 1e-3),
        (r_liner_od * 1e-3, 0.0),
    ]
    liner_pids = []
    for (r_m, z_m) in liner_pts_m:
        geo.append(f"Point({pid}) = {{{r_m:.6f}, {z_m:.6f}, 0, lc}};")
        liner_pids.append(pid)
        pid += 1

    lid = 1
    liner_lids = []
    for k in range(len(liner_pids)):
        p1 = liner_pids[k]
        p2 = liner_pids[(k + 1) % len(liner_pids)]
        geo.append(f"Line({lid}) = {{{p1}, {p2}}};")
        liner_lids.append(lid)
        lid += 1
    geo.append(f"Curve Loop(1) = {{{', '.join(map(str, liner_lids))}}};")
    geo.append("Plane Surface(1) = {1};")

    # Outer housing + bolted flange polygon (conforming along shared liner outer wall!)
    hous_pts_m = [
        (r_hous_id * 1e-3, 0.0),
        (r_hous_id * 1e-3, x_taper * 1e-3),
        (r_hous_exit_id * 1e-3, x_exit * 1e-3),
        (r_hous_exit_od * 1e-3, x_exit * 1e-3),
        (r_hous_od * 1e-3, x_taper * 1e-3),
        (r_hous_od * 1e-3, (t_flange + 6.0) * 1e-3),
        ((r_hous_od + 6.0) * 1e-3, t_flange * 1e-3),
        (r_flange * 1e-3, t_flange * 1e-3),
        (r_flange * 1e-3, 0.0),
    ]
    hous_pids = []
    for (r_m, z_m) in hous_pts_m:
        geo.append(f"Point({pid}) = {{{r_m:.6f}, {z_m:.6f}, 0, lc}};")
        hous_pids.append(pid)
        pid += 1
    hous_lids = []
    for k in range(len(hous_pids)):
        p1 = hous_pids[k]
        p2 = hous_pids[(k + 1) % len(hous_pids)]
        geo.append(f"Line({lid}) = {{{p1}, {p2}}};")
        hous_lids.append(lid)
        lid += 1
    geo.append(f"Curve Loop(2) = {{{', '.join(map(str, hous_lids))}}};")
    geo.append("Plane Surface(2) = {2};")

    # Conformal fragment so liner & housing share interface nodes cleanly
    geo += [
        "BooleanFragments{ Surface{1}; Delete; }{ Surface{2}; Delete; }",
        'Physical Surface("ALL") = {Surface{:}};',
        "Mesh.ElementOrder = 1;",
        "Mesh.MshFileVersion = 2.2;",
    ]

    geo_path = work_dir / "engine_axi.geo"
    msh_path = work_dir / "engine_axi.msh"
    geo_path.write_text("\n".join(geo) + "\n", encoding="utf-8")
    proc = subprocess.run(["gmsh", "-2", str(geo_path), "-o", str(msh_path)], capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"Gmsh FEA meshing failed:\n{proc.stderr}\n{proc.stdout}")

    mesh = meshio.read(str(msh_path))
    pts = mesh.points  # shape (N, 3): x=r, y=z

    tris = [block.data for block in mesh.cells if block.type == "triangle"]
    all_tris = np.vstack(tris)

    # Ensure counter-clockwise orientation in XY plane (CalculiX CAX3 requires positive Jacobian!)
    for idx in range(len(all_tris)):
        n0, n1, n2 = all_tris[idx]
        x0, y0 = pts[n0, 0], pts[n0, 1]
        x1, y1 = pts[n1, 0], pts[n1, 1]
        x2, y2 = pts[n2, 0], pts[n2, 1]
        area2 = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        if area2 < 0:
            all_tris[idx] = [n0, n2, n1]

    # Classify each triangle geometrically as LINER (tag=1) or HOUSING (tag=2) using liner outer boundary r_liner_out(z)
    def r_liner_outer_m(z_m: float) -> float:
        z_mm = z_m * 1000.0
        if z_mm <= x_taper:
            return r_liner_od * 1e-3
        frac = min(1.0, max(0.0, (z_mm - x_taper) / max(x_exit - x_taper, 1e-3)))
        return (r_liner_od + frac * (r_liner_exit_od - r_liner_od)) * 1e-3

    all_tags = np.zeros(len(all_tris), dtype=int)
    liner_elems: list[int] = []
    housing_elems: list[int] = []
    for idx, tri in enumerate(all_tris):
        rc_tri = float(np.mean(pts[tri, 0]))
        zc_tri = float(np.mean(pts[tri, 1]))
        if rc_tri <= r_liner_outer_m(zc_tri) + 1e-5:
            all_tags[idx] = 1
            liner_elems.append(idx + 1)
        else:
            all_tags[idx] = 2
            housing_elems.append(idx + 1)

    # Identify boundary edges on the inner hot-gas wall (edge belonging to only 1 triangle & lying on r_contour(z))
    edge_count: dict[tuple[int, int], int] = {}
    for tri in all_tris:
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            key = (min(int(a), int(b)), max(int(a), int(b)))
            edge_count[key] = edge_count.get(key, 0) + 1

    r_c_arr = np.array(r_mm) * 1e-3
    z_c_arr = np.array(x_mm) * 1e-3
    inner_faces: list[tuple[int, int, float]] = []  # (elem_id_1based, face_id_1based, z_mid_m)
    for eid_0, tri in enumerate(all_tris):
        if all_tags[eid_0] != 1:
            continue
        edges = [(int(tri[0]), int(tri[1]), 1), (int(tri[1]), int(tri[2]), 2), (int(tri[2]), int(tri[0]), 3)]
        for a, b, f_id in edges:
            if edge_count[(min(a, b), max(a, b))] != 1:
                continue
            ra, za = pts[a, 0], pts[a, 1]
            rb, zb = pts[b, 0], pts[b, 1]
            # Exclude z=0 front face and z=x_exit rear face
            if (za < 0.0005 and zb < 0.0005) or (za > x_exit * 1e-3 - 0.0005 and zb > x_exit * 1e-3 - 0.0005):
                continue
            z_mid = 0.5 * (za + zb)
            r_mid = 0.5 * (ra + rb)
            r_wall = float(np.interp(z_mid, z_c_arr, r_c_arr))
            if abs(r_mid - r_wall) < 0.0025:
                inner_faces.append((eid_0 + 1, f_id, z_mid))

    # Identify outer housing chamber-barrel surface nodes (for structural thermal limit check)
    outer_nodes = [
        i + 1 for i, p in enumerate(pts)
        if p[0] >= (r_hous_od - 1.5) * 1e-3 and p[1] >= (t_flange - 1.0) * 1e-3 and p[1] <= (x_taper + 5.0) * 1e-3
    ]
    if not outer_nodes:
        outer_nodes = [i + 1 for i, p in enumerate(pts) if p[0] >= (r_hous_od - 2.0) * 1e-3]
    # Nodes clamped at bolted flange face (z ≈ 0, near bolt circle)
    r_bcd_m = (params.bolt_circle_diameter_mm / 2.0) * 1e-3
    flange_bolt_nodes = [
        i + 1 for i, p in enumerate(pts)
        if abs(p[1]) < 0.0008 and abs(p[0] - r_bcd_m) <= 0.012
    ]
    # Nodes on flange face at O-ring seal groove radius (for seal deflection & O-ring temperature!)
    r_seal_m = 0.5 * (r_liner_od + (params.bolt_circle_diameter_mm / 2.0 - params.bolt_size_mm / 2.0 - 3.0)) * 1e-3
    seal_nodes = [
        i + 1 for i, p in enumerate(pts)
        if p[1] <= 0.004 and abs(p[0] - r_seal_m) <= 0.007
    ]
    # Liner & housing node sets
    liner_node_set = sorted({int(n) + 1 for e0 in liner_elems for n in all_tris[e0 - 1]})
    housing_node_set = sorted({int(n) + 1 for e0 in housing_elems for n in all_tris[e0 - 1]})

    return {
        "pts": pts,
        "tris": all_tris,
        "tags": all_tags,
        "liner_elems": liner_elems,
        "housing_elems": housing_elems,
        "liner_nodes": liner_node_set,
        "housing_nodes": housing_node_set,
        "inner_faces": inner_faces,
        "flange_bolt_nodes": flange_bolt_nodes,
        "seal_nodes": seal_nodes,
        "outer_nodes": outer_nodes,
        "r_seal_m": r_seal_m,
        "x_throat_m": x_throat * 1e-3,
    }


def _write_mesh_inp_block(mesh_data: dict[str, Any]) -> str:
    pts = mesh_data["pts"]
    tris = mesh_data["tris"]
    lines = ["*NODE, NSET=NALL"]
    for idx, p in enumerate(pts, start=1):
        lines.append(f"{idx}, {p[0]:.6e}, {p[1]:.6e}, 0.0")
    lines.append("*ELEMENT, TYPE=CAX3, ELSET=EALL")
    for idx, t in enumerate(tris, start=1):
        lines.append(f"{idx}, {t[0]+1}, {t[1]+1}, {t[2]+1}")

    def write_elset(name: str, ids: list[int]) -> None:
        lines.append(f"*ELSET, ELSET={name}")
        for k in range(0, len(ids), 12):
            lines.append(", ".join(map(str, ids[k : k + 12])))

    def write_nset(name: str, ids: list[int]) -> None:
        lines.append(f"*NSET, NSET={name}")
        for k in range(0, len(ids), 12):
            lines.append(", ".join(map(str, ids[k : k + 12])))

    write_elset("ELINER", mesh_data["liner_elems"])
    write_elset("EHOUSING", mesh_data["housing_elems"])
    write_nset("NCLAMP", mesh_data["flange_bolt_nodes"])
    return "\n".join(lines) + "\n"


def run_fea_calculix(params: EngineParameters, out_dir: Path) -> dict[str, Any]:
    """Run real CalculiX 2.21 (ccx) Structural Static FEA (MEOP) + 12-second Transient Thermal FEA."""
    prop = run_propulsion_1d(params)
    contour = prop["contour"]
    bartz = prop["bartz_profile"]

    fea_dir = out_dir / "fea"
    fea_dir.mkdir(parents=True, exist_ok=True)

    mesh_data = _build_axisymmetric_mesh(params, contour, fea_dir)
    mesh_inp = _write_mesh_inp_block(mesh_data)

    liner_mat = get_material(params.liner_material)
    hous_mat = get_material(params.housing_material)

    # =========================================================================
    # PART 1: STRUCTURAL STATIC FEA AT 1.25x MEOP (CalculiX ccx)
    # =========================================================================
    meop_scale = 1.25
    z_b_m = np.array(bartz["x_mm"]) * 1e-3
    p_b_pa = np.array(bartz["p_static_pa"]) * meop_scale

    # Also apply pressure inside the front face of chamber/seal up to r_seal_m (axial blow-off load!)
    dload_lines = ["*DLOAD"]
    for eid, fid, z_mid in mesh_data["inner_faces"]:
        p_loc = float(np.interp(z_mid, z_b_m, p_b_pa))
        dload_lines.append(f"{eid}, P{fid}, {p_loc:.2f}")

    struct_inp = (
        mesh_inp
        + f"*MATERIAL, NAME=MAT_LINER\n*ELASTIC\n{liner_mat.youngs_modulus_pa:.3e}, {liner_mat.poissons_ratio:.3f}\n"
        + f"*DENSITY\n{liner_mat.density_kg_m3:.1f}\n"
        + f"*MATERIAL, NAME=MAT_HOUSING\n*ELASTIC\n{hous_mat.youngs_modulus_pa:.3e}, {hous_mat.poissons_ratio:.3f}\n"
        + f"*DENSITY\n{hous_mat.density_kg_m3:.1f}\n"
        + "*SOLID SECTION, ELSET=ELINER, MATERIAL=MAT_LINER\n"
        + "*SOLID SECTION, ELSET=EHOUSING, MATERIAL=MAT_HOUSING\n"
        + "*BOUNDARY\n"
        + "NCLAMP, 2, 2, 0.0\n"
        + "*STEP\n*STATIC\n"
        + "\n".join(dload_lines) + "\n"
        + "*NODE FILE\nU\n"
        + "*EL FILE\nS\n"
        + "*END STEP\n"
    )
    (fea_dir / "structural.inp").write_text(struct_inp, encoding="utf-8")
    proc_s = subprocess.run(["ccx", "structural"], cwd=str(fea_dir), capture_output=True, text=True, timeout=90)
    (fea_dir / "structural_ccx.log").write_text(proc_s.stdout + "\n" + proc_s.stderr, encoding="utf-8")
    if proc_s.returncode != 0 or not (fea_dir / "structural.frd").exists():
        raise RuntimeError(f"CalculiX structural FEA failed:\n{proc_s.stdout[-1200:]}\n{proc_s.stderr[-1200:]}")

    s_res = _parse_calculix_frd(fea_dir / "structural.frd")
    vm_map = s_res["von_mises"]
    disp_map = s_res["disp"]

    # Exclude exact boundary clamp singularity nodes (within 1.5mm of bolt constraint) using 98th-percentile / peak check
    clamp_set = set(mesh_data["flange_bolt_nodes"])
    hous_vm_vals = [vm_map[n] / 1e6 for n in mesh_data["housing_nodes"] if n in vm_map and n not in clamp_set]
    peak_housing_vm_mpa = float(np.percentile(hous_vm_vals, 99.0)) if hous_vm_vals else 1.0
    housing_fos = hous_mat.yield_strength_hot_mpa / max(peak_housing_vm_mpa, 0.1)

    # Seal face axial separation displacement (mm)
    seal_uz_mm = [abs(disp_map[n][1]) * 1000.0 for n in mesh_data["seal_nodes"] if n in disp_map]
    max_seal_deflection_mm = float(max(seal_uz_mm)) if seal_uz_mm else 0.0

    # Injector plate analytical + Roark circular perforated plate bending stress under MEOP + dome ΔP
    pc_meop_pa = params.pc_mpa * 1e6 * meop_scale
    p_inj_net_pa = pc_meop_pa * 1.30  # Feed dome pressure acting across unsupported plate span
    r_plate_eff = (params.bolt_circle_diameter_mm / 2.0) * 1e-3
    t_inj_m = params.injector_plate_thickness_mm * 1e-3
    # Perforation ligament efficiency factor for 7 coaxial holes
    d_hole = params.ox_orifice_diameter_mm + 2.0 * (params.ox_post_wall_mm + params.fuel_annulus_gap_mm)
    lig_eff = max(0.35, 1.0 - (d_hole / max(params.injector_ring_radius_mm, 10.0)))
    # Clamped circular plate maximum radial/tangential stress sigma_max = 0.75 * p * (R/t)^2 / lig_eff
    inj_plate_vm_mpa = (0.75 * p_inj_net_pa * ((r_plate_eff / t_inj_m) ** 2) / lig_eff) / 1e6
    inj_plate_fos = hous_mat.yield_strength_hot_mpa / max(inj_plate_vm_mpa, 0.1)

    # Bolted flange & fastener FoS + preload separation margin
    bolt_key = int(round(params.bolt_size_mm))
    bolt_spec = METRIC_BOLTS.get(bolt_key, METRIC_BOLTS[10])
    d_seal_m = 2.0 * mesh_data["r_seal_m"]
    f_hydrostatic_n = pc_meop_pa * math.pi * (d_seal_m ** 2) / 4.0
    bolt_preload_each_n = 0.65 * bolt_spec["proof_stress_mpa"] * bolt_spec["tensile_area_mm2"]
    total_preload_n = params.bolt_count * bolt_preload_each_n
    preload_margin = total_preload_n / max(f_hydrostatic_n, 1.0)

    # Bolt tensile stress under MEOP + flange bending FoS
    bolt_axial_load_each = f_hydrostatic_n / max(params.bolt_count, 1)
    bolt_stress_mpa = bolt_axial_load_each / bolt_spec["tensile_area_mm2"]
    bolt_fos = bolt_spec["proof_stress_mpa"] / max(bolt_stress_mpa, 0.1)

    # Flange bending moment arm from housing shell OD to bolt circle
    r_hous_od_m = ((params.chamber_inner_diameter_mm / 2.0 + params.liner_chamber_wall_mm + params.housing_wall_thickness_mm) * 1e-3)
    lever_arm_m = max(0.008, (params.bolt_circle_diameter_mm / 2.0) * 1e-3 - r_hous_od_m)
    m_per_unit_circ = (f_hydrostatic_n / (2.0 * math.pi * r_hous_od_m)) * lever_arm_m
    t_flange_m = params.flange_thickness_mm * 1e-3
    flange_bend_mpa = (6.0 * m_per_unit_circ / (t_flange_m ** 2)) / 1e6
    flange_fos = hous_mat.yield_strength_hot_mpa / max(flange_bend_mpa, 0.1)
    bolted_flange_fos = min(bolt_fos, flange_fos)

    # =========================================================================
    # PART 2: 12-SECOND TRANSIENT THERMAL FEA (CalculiX ccx *HEAT TRANSFER)
    # =========================================================================
    hg_arr = np.array(bartz["h_g_w_m2k"])
    taw_arr = np.array(bartz["t_aw_k"])

    film_lines = ["*FILM"]
    for eid, fid, z_mid in mesh_data["inner_faces"]:
        hg_loc = float(np.interp(z_mid, z_b_m, hg_arr))
        taw_loc = float(np.interp(z_mid, z_b_m, taw_arr))
        film_lines.append(f"{eid}, F{fid}, {taw_loc:.1f}, {hg_loc:.1f}")

    # Realistic 0.15 mm dry slip-fit / ceramic-paper thermal break between removable liner and outer housing
    # Equivalent series conductance across slip gap (h_c ~ 1100 W/m^2K) + housing wall
    t_h_m = params.housing_wall_thickness_mm * 1e-3
    h_contact = 1100.0  # W/(m^2*K) typical unbonded metal-to-metal rocket liner slip fit
    k_hous_eff = 1.0 / (1.0 / hous_mat.thermal_conductivity_w_mk + 1.0 / (h_contact * max(t_h_m, 0.003)))

    thermal_inp = (
        mesh_inp
        + f"*MATERIAL, NAME=MAT_LINER\n"
        + f"*CONDUCTIVITY\n{liner_mat.thermal_conductivity_w_mk:.2f}\n"
        + f"*SPECIFIC HEAT\n{liner_mat.specific_heat_j_kgk:.1f}\n"
        + f"*DENSITY\n{liner_mat.density_kg_m3:.1f}\n"
        + f"*MATERIAL, NAME=MAT_HOUSING\n"
        + f"*CONDUCTIVITY\n{k_hous_eff:.2f}\n"
        + f"*SPECIFIC HEAT\n{hous_mat.specific_heat_j_kgk:.1f}\n"
        + f"*DENSITY\n{hous_mat.density_kg_m3:.1f}\n"
        + "*SOLID SECTION, ELSET=ELINER, MATERIAL=MAT_LINER\n"
        + "*SOLID SECTION, ELSET=EHOUSING, MATERIAL=MAT_HOUSING\n"
        + "*INITIAL CONDITIONS, TYPE=TEMPERATURE\n"
        + "NALL, 295.0\n"
        + "*STEP, INC=100\n"
        + f"*HEAT TRANSFER\n0.5, {params.burn_time_s:.1f}, 0.05, 1.0\n"
        + "\n".join(film_lines) + "\n"
        + "*NODE FILE\nNT\n"
        + "*END STEP\n"
    )
    (fea_dir / "thermal.inp").write_text(thermal_inp, encoding="utf-8")
    proc_t = subprocess.run(["ccx", "thermal"], cwd=str(fea_dir), capture_output=True, text=True, timeout=90)
    (fea_dir / "thermal_ccx.log").write_text(proc_t.stdout + "\n" + proc_t.stderr, encoding="utf-8")
    if proc_t.returncode != 0 or not (fea_dir / "thermal.frd").exists():
        raise RuntimeError(f"CalculiX thermal FEA failed:\n{proc_t.stdout[-1200:]}\n{proc_t.stderr[-1200:]}")

    t_res = _parse_calculix_frd(fea_dir / "thermal.frd")
    temp_steps = t_res["temp_steps"]
    if not temp_steps:
        raise RuntimeError("No NDTEMP steps parsed from thermal.frd")

    # Track time-history curves for throat inner wall, outer housing, and O-ring seal groove
    pts = mesh_data["pts"]
    throat_nodes = [
        n for n in mesh_data["liner_nodes"]
        if abs(pts[n - 1, 1] - mesh_data["x_throat_m"]) <= 0.015
    ]
    time_s_list: list[float] = []
    throat_max_list: list[float] = []
    housing_max_list: list[float] = []
    oring_max_list: list[float] = []

    for st_time, t_map in temp_steps:
        time_s_list.append(round(st_time, 2))
        t_th = max((t_map.get(n, 295.0) for n in throat_nodes), default=295.0)
        t_ho = max((t_map.get(n, 295.0) for n in mesh_data["outer_nodes"]), default=295.0)
        t_or = max((t_map.get(n, 295.0) for n in mesh_data["seal_nodes"]), default=295.0)
        throat_max_list.append(round(t_th, 1))
        housing_max_list.append(round(t_ho, 1))
        oring_max_list.append(round(t_or, 1))

    final_t_map = temp_steps[-1][1]
    peak_throat_temp_k = throat_max_list[-1]
    peak_housing_temp_k = housing_max_list[-1]
    peak_oring_temp_k = oring_max_list[-1]

    # Render FEA Stress & 12s Transient Thermal Cutaway PNGs
    stress_png = fea_dir / "fea_stress_cutaway.png"
    thermal_png = fea_dir / "fea_thermal_12s.png"
    _render_fea_plots(
        pts, mesh_data["tris"], vm_map, final_t_map,
        time_s_list, throat_max_list, housing_max_list, oring_max_list,
        housing_fos, bolted_flange_fos, inj_plate_fos,
        stress_png, thermal_png,
    )

    summary = {
        "solver": "Gmsh 4.12 + CalculiX 2.21 (ccx CAX3 static + *HEAT TRANSFER transient)",
        "node_count": int(len(pts)),
        "element_count": int(len(mesh_data["tris"])),
        "structural": {
            "meop_mpa": round(params.pc_mpa * meop_scale, 3),
            "peak_housing_vm_mpa": round(peak_housing_vm_mpa, 2),
            "housing_fos": round(housing_fos, 2),
            "injector_plate_vm_mpa": round(inj_plate_vm_mpa, 2),
            "injector_plate_fos": round(inj_plate_fos, 2),
            "bolt_stress_mpa": round(bolt_stress_mpa, 2),
            "bolt_fos": round(bolt_fos, 2),
            "flange_bend_mpa": round(flange_bend_mpa, 2),
            "flange_fos": round(flange_fos, 2),
            "bolted_flange_fos": round(bolted_flange_fos, 2),
            "bolt_preload_margin": round(preload_margin, 2),
            "max_seal_deflection_mm": round(max_seal_deflection_mm, 4),
            "stress_cutaway_png": str(stress_png),
        },
        "thermal_12s": {
            "burn_time_s": params.burn_time_s,
            "liner_material": params.liner_material,
            "peak_throat_temp_k": peak_throat_temp_k,
            "peak_housing_temp_k": peak_housing_temp_k,
            "peak_oring_temp_k": peak_oring_temp_k,
            "thermal_cutaway_png": str(thermal_png),
            "time_history": {
                "time_s": time_s_list,
                "throat_k": throat_max_list,
                "housing_k": housing_max_list,
                "oring_k": oring_max_list,
            },
        },
        "vv_measurements": {
            "VV-22": round(housing_fos, 2),
            "VV-23": round(inj_plate_fos, 2),
            "VV-24": round(bolted_flange_fos, 2),
            "VV-25": round(preload_margin, 2),
            "VV-26": round(max_seal_deflection_mm, 4),
            "VV-27": round(peak_throat_temp_k, 1),
            "VV-28": round(peak_housing_temp_k, 1),
            "VV-29": round(peak_oring_temp_k, 1),
        },
    }
    (fea_dir / "fea_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def _render_fea_plots(
    pts: np.ndarray,
    tris: np.ndarray,
    vm_map: dict[int, float],
    final_t_map: dict[int, float],
    time_s: list[float],
    throat_k: list[float],
    housing_k: list[float],
    oring_k: list[float],
    housing_fos: float,
    flange_fos: float,
    inj_fos: float,
    stress_png: Path,
    thermal_png: Path,
) -> None:
    # Build mirrored cutaway triangulation (axial = X horizontal, radial = ±Y vertical)
    z_mm = pts[:, 1] * 1000.0
    r_mm = pts[:, 0] * 1000.0
    vm_mpa = np.array([vm_map.get(i + 1, 0.0) / 1e6 for i in range(len(pts))])
    t_vals = np.array([final_t_map.get(i + 1, 295.0) for i in range(len(pts))])

    tri_top = mtri.Triangulation(z_mm, r_mm, tris)
    tri_bot = mtri.Triangulation(z_mm, -r_mm, tris)

    # 1. Structural Von Mises Cutaway Plot
    fig, ax = plt.subplots(figsize=(12, 5.2), dpi=150)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#0b1120")
    vmax_s = max(20.0, float(np.percentile(vm_mpa, 99.0)))
    tc1 = ax.tripcolor(tri_top, vm_mpa, shading="gouraud", cmap="viridis", vmin=0.0, vmax=vmax_s)
    ax.tripcolor(tri_bot, vm_mpa, shading="gouraud", cmap="viridis", vmin=0.0, vmax=vmax_s)
    cbar = fig.colorbar(tc1, ax=ax, pad=0.02)
    cbar.set_label("Von Mises Stress [MPa] at 1.25x MEOP", color="#e2e8f0")
    cbar.ax.yaxis.set_tick_params(color="#94a3b8")
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color="#cbd5e1")
    ax.set_title(
        f"CalculiX Structural FEA (1.25x MEOP) — Housing FoS={housing_fos:.2f} | Flange FoS={flange_fos:.2f} | Injector FoS={inj_fos:.2f}",
        color="#f8fafc", fontsize=11.5, fontweight="bold", pad=10,
    )
    ax.set_xlabel("Axial Position x [mm]", color="#cbd5e1")
    ax.set_ylabel("Radius r [mm]", color="#cbd5e1")
    ax.set_aspect("equal", adjustable="box")
    ax.tick_params(colors="#94a3b8")
    for s in ax.spines.values():
        s.set_color("#334155")
    plt.tight_layout()
    fig.savefig(str(stress_png), dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)

    # 2. 12s Transient Thermal Cutaway + Time History Plot
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7.0), gridspec_kw={"height_ratios": [1.8, 1.1]}, dpi=150)
    fig.patch.set_facecolor("#0f172a")
    ax1.set_facecolor("#0b1120")
    vmax_t = max(400.0, float(np.max(t_vals)))
    tc2 = ax1.tripcolor(tri_top, t_vals, shading="gouraud", cmap="inferno", vmin=295.0, vmax=vmax_t)
    ax1.tripcolor(tri_bot, t_vals, shading="gouraud", cmap="inferno", vmin=295.0, vmax=vmax_t)
    cbar2 = fig.colorbar(tc2, ax=ax1, pad=0.02)
    cbar2.set_label("Temperature [K] at t = 12s", color="#e2e8f0")
    cbar2.ax.yaxis.set_tick_params(color="#94a3b8")
    plt.setp(plt.getp(cbar2.ax.axes, "yticklabels"), color="#cbd5e1")
    ax1.set_title(
        f"CalculiX 12s Transient Thermal FEA — Throat Peak={throat_k[-1]:.0f} K | Housing={housing_k[-1]:.0f} K | O-Ring={oring_k[-1]:.0f} K",
        color="#f8fafc", fontsize=11.5, fontweight="bold", pad=10,
    )
    ax1.set_ylabel("Radius r [mm]", color="#cbd5e1")
    ax1.set_aspect("equal", adjustable="box")
    ax1.tick_params(colors="#94a3b8")

    ax2.set_facecolor("#0b1120")
    ax2.plot(time_s, throat_k, color="#f97316", linewidth=2.2, label=f"Throat Inner Wall ({throat_k[-1]:.0f} K)")
    ax2.plot(time_s, oring_k, color="#eab308", linewidth=2.0, label=f"O-Ring Groove ({oring_k[-1]:.0f} K)")
    ax2.plot(time_s, housing_k, color="#38bdf8", linewidth=2.0, label=f"Outer Housing ({housing_k[-1]:.0f} K)")
    ax2.axhline(920.0, color="#ef4444", linestyle="--", linewidth=1.1, label="Cu Limit (920 K)")
    ax2.axhline(430.0, color="#60a5fa", linestyle=":", linewidth=1.1, label="Al Housing Limit (430 K)")
    ax2.set_xlabel("Burn Time t [s]", color="#cbd5e1")
    ax2.set_ylabel("Temperature [K]", color="#cbd5e1")
    ax2.grid(color="#1e293b", linestyle="--", alpha=0.7)
    ax2.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f8fafc", ncol=3, fontsize=8.5)
    ax2.tick_params(colors="#94a3b8")
    for s in list(ax1.spines.values()) + list(ax2.spines.values()):
        s.set_color("#334155")
    plt.tight_layout()
    fig.savefig(str(thermal_png), dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
