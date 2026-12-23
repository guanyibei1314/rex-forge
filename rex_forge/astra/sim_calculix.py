"""Vera's Gmsh + CalculiX 2.21 Steady-State Coupled Regenerative Thermal & MEOP Structural FEA for Astra-25."""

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

from rex_forge.astra.cycle_1d import run_astra_cycle_1d
from rex_forge.astra.models import AstraParameters
from rex_forge.tools.fea_calculix import _parse_calculix_frd


def run_astra_fea_calculix(params: AstraParameters, out_dir: Path) -> dict[str, Any]:
    """Run Gmsh + CalculiX 2.21 steady-state regenerative thermal FEA & MEOP structural FEA on CuCrZr liner + Inconel 718 jacket."""
    cyc = run_astra_cycle_1d(params)
    contour = cyc["contour"]
    prof = cyc["axial_profiles"]
    p_bal = cyc["expander_power_balance"]

    fea_dir = out_dir / "fea"
    fea_dir.mkdir(parents=True, exist_ok=True)

    # Build 2D axisymmetric cross-section of CuCrZr hot wall + regen channel layer + Inconel 718 closeout jacket
    x_mm = np.array(contour["x_mm"])
    r_mm = np.array(contour["r_mm"])
    x_throat_mm = contour["x_throat_mm"]
    x_split_mm = x_throat_mm + 0.62 * (contour["x_exit_mm"] - x_throat_mm)
    mask = x_mm <= x_split_mm
    xs = x_mm[mask][::2]
    rs = r_mm[mask][::2]
    if xs[-1] != x_mm[mask][-1]:
        xs = np.append(xs, x_mm[mask][-1])
        rs = np.append(rs, r_mm[mask][-1])

    tw = params.hot_wall_thickness_mm
    h_ch = params.channel_height_mm
    t_jac = params.jacket_thickness_mm

    # 3-layer conformal axisymmetric cross-section:
    #   Layer 1 (CuCrZr hot wall): r -> r + tw
    #   Layer 2 (Milled CuCrZr channel ribs / coolant zone): r + tw -> r + tw + h_ch
    #   Layer 3 (Inconel 718 closeout structural jacket): r + tw + h_ch -> r + tw + h_ch + t_jac
    geo: list[str] = ['SetFactory("OpenCASCADE");', "lc = 0.0022;"]
    pid = 1
    lid = 1

    def add_band(r_in_arr: np.ndarray, r_out_arr: np.ndarray, surf_id: int) -> None:
        nonlocal pid, lid
        pts_m = [(r * 1e-3, z * 1e-3) for r, z in zip(r_in_arr, xs)] + [
            (r * 1e-3, z * 1e-3) for r, z in zip(r_out_arr[::-1], xs[::-1])
        ]
        pids = []
        for rm, zm in pts_m:
            geo.append(f"Point({pid}) = {{{rm:.6f}, {zm:.6f}, 0, lc}};")
            pids.append(pid)
            pid += 1
        lids = []
        for k in range(len(pids)):
            geo.append(f"Line({lid}) = {{{pids[k]}, {pids[(k + 1) % len(pids)]}}};")
            lids.append(lid)
            lid += 1
        geo.append(f"Curve Loop({surf_id}) = {{{', '.join(map(str, lids))}}};")
        geo.append(f"Plane Surface({surf_id}) = {{{surf_id}}};")

    add_band(rs, rs + tw, 1)
    add_band(rs + tw, rs + tw + h_ch, 2)
    add_band(rs + tw + h_ch, rs + tw + h_ch + t_jac, 3)

    geo += [
        "BooleanFragments{ Surface{1}; Surface{2}; Surface{3}; Delete; }{ }",
        'Physical Surface("ALL") = {Surface{:}};',
        "Mesh.ElementOrder = 1;",
        "Mesh.MshFileVersion = 2.2;",
    ]
    geo_p = fea_dir / "astra_axi.geo"
    msh_p = fea_dir / "astra_axi.msh"
    geo_p.write_text("\n".join(geo) + "\n", encoding="utf-8")
    proc = subprocess.run(["gmsh", "-2", str(geo_p), "-o", str(msh_p)], capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"Gmsh Astra FEA failed:\n{proc.stderr}")

    mesh = meshio.read(str(msh_p))
    pts = mesh.points
    tris = np.vstack([b.data for b in mesh.cells if b.type == "triangle"])
    for idx in range(len(tris)):
        n0, n1, n2 = tris[idx]
        if (pts[n1, 0] - pts[n0, 0]) * (pts[n2, 1] - pts[n0, 1]) - (pts[n1, 1] - pts[n0, 1]) * (pts[n2, 0] - pts[n0, 0]) < 0:
            tris[idx] = [n0, n2, n1]

    # Classify each triangle into Layer 1 (HOTWALL), Layer 2 (RIB_CHANNEL), Layer 3 (JACKET)
    xs_m, rs_m = xs * 1e-3, rs * 1e-3
    hot_elems, rib_elems, jac_elems = [], [], []
    tags = np.zeros(len(tris), dtype=int)
    for idx, tri in enumerate(tris):
        rc_t = float(np.mean(pts[tri, 0]))
        zc_t = float(np.mean(pts[tri, 1]))
        r_in = float(np.interp(zc_t, xs_m, rs_m))
        dr_mm = (rc_t - r_in) * 1000.0
        if dr_mm <= tw + 0.05:
            tags[idx] = 1
            hot_elems.append(idx + 1)
        elif dr_mm <= tw + h_ch + 0.05:
            tags[idx] = 2
            rib_elems.append(idx + 1)
        else:
            tags[idx] = 3
            jac_elems.append(idx + 1)

    # Detect boundary edges on inner hot-gas wall (r ≈ rs_m) and coolant interface (edges between Layer 1 & Layer 2)
    edge_count: dict[tuple[int, int], int] = {}
    for tri in tris:
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            key = (min(int(a), int(b)), max(int(a), int(b)))
            edge_count[key] = edge_count.get(key, 0) + 1

    hot_faces: list[tuple[int, int, float]] = []
    cool_faces: list[tuple[int, int, float]] = []
    for eid_0, tri in enumerate(tris):
        edges = [(int(tri[0]), int(tri[1]), 1), (int(tri[1]), int(tri[2]), 2), (int(tri[2]), int(tri[0]), 3)]
        for a, b, fid in edges:
            za, zb = pts[a, 1], pts[b, 1]
            ra, rb = pts[a, 0], pts[b, 0]
            if (za < 0.0004 and zb < 0.0004) or (za > xs_m[-1] - 0.0004 and zb > xs_m[-1] - 0.0004):
                continue
            zm = 0.5 * (za + zb)
            rm = 0.5 * (ra + rb)
            r_in = float(np.interp(zm, xs_m, rs_m))
            if tags[eid_0] == 1 and edge_count[(min(a, b), max(a, b))] == 1 and abs(rm - r_in) < 0.0008:
                hot_faces.append((eid_0 + 1, fid, zm))
            elif tags[eid_0] == 1 and abs((rm - r_in) * 1000.0 - tw) < 0.25:
                cool_faces.append((eid_0 + 1, fid, zm))

    clamp_nodes = [i + 1 for i, p in enumerate(pts) if p[1] < 0.0008]
    hot_nodes = sorted({int(n) + 1 for e in hot_elems for n in tris[e - 1]})
    jac_nodes = sorted({int(n) + 1 for e in jac_elems for n in tris[e - 1]})

    # Common CalculiX mesh block
    inp_lines = ["*NODE, NSET=NALL"]
    for i, p in enumerate(pts, start=1):
        inp_lines.append(f"{i}, {p[0]:.6e}, {p[1]:.6e}, 0.0")
    inp_lines.append("*ELEMENT, TYPE=CAX3, ELSET=EALL")
    for i, t in enumerate(tris, start=1):
        inp_lines.append(f"{i}, {t[0]+1}, {t[1]+1}, {t[2]+1}")
    for name, ids in [("EHOT", hot_elems), ("ERIB", rib_elems), ("EJAC", jac_elems)]:
        inp_lines.append(f"*ELSET, ELSET={name}")
        for k in range(0, len(ids), 12):
            inp_lines.append(", ".join(map(str, ids[k : k + 12])))
    inp_lines.append("*NSET, NSET=NCLAMP")
    for k in range(0, len(clamp_nodes), 12):
        inp_lines.append(", ".join(map(str, clamp_nodes[k : k + 12])))
    mesh_inp = "\n".join(inp_lines) + "\n"

    # --- 1. STEADY-STATE REGENERATIVE THERMAL FEA (*HEAT TRANSFER, STEADY STATE) ---
    x_p_m = np.array(prof["x_mm"]) * 1e-3
    hg_p = np.array(prof["h_g_w_m2k"])
    taw_p = np.array(prof["t_aw_k"])
    hc_p = np.array(prof["h_c_w_m2k"])
    tb_p = np.array(prof["t_bulk_k"])

    film_lines = ["*FILM"]
    for eid, fid, zm in hot_faces:
        film_lines.append(f"{eid}, F{fid}, {float(np.interp(zm, x_p_m, taw_p)):.1f}, {float(np.interp(zm, x_p_m, hg_p)):.1f}")
    for eid, fid, zm in cool_faces:
        film_lines.append(f"{eid}, F{fid}, {float(np.interp(zm, x_p_m, tb_p)):.1f}, {float(np.interp(zm, x_p_m, hc_p)):.1f}")

    # Effective homogenized conductivity for milled CuCrZr rib layer (rib fill fraction ~0.35)
    rib_frac = min(0.65, max(0.20, params.rib_width_throat_mm / max(params.rib_width_throat_mm + cyc["regen_cooling"]["throat_channel_width_mm"], 0.5)))
    thermal_inp = (
        mesh_inp
        + "*MATERIAL, NAME=CUCRZR\n*CONDUCTIVITY\n320.0\n*SPECIFIC HEAT\n385.0\n*DENSITY\n8900.0\n"
        + f"*MATERIAL, NAME=CUCRZR_RIB\n*CONDUCTIVITY\n{320.0 * rib_frac:.1f}\n*SPECIFIC HEAT\n385.0\n*DENSITY\n{8900.0 * rib_frac:.1f}\n"
        + "*MATERIAL, NAME=INCONEL718\n*CONDUCTIVITY\n11.4\n*SPECIFIC HEAT\n435.0\n*DENSITY\n8190.0\n"
        + "*SOLID SECTION, ELSET=EHOT, MATERIAL=CUCRZR\n"
        + "*SOLID SECTION, ELSET=ERIB, MATERIAL=CUCRZR_RIB\n"
        + "*SOLID SECTION, ELSET=EJAC, MATERIAL=INCONEL718\n"
        + "*STEP\n*HEAT TRANSFER, STEADY STATE\n"
        + "\n".join(film_lines) + "\n"
        + "*NODE FILE\nNT\n*END STEP\n"
    )
    (fea_dir / "astra_thermal.inp").write_text(thermal_inp, encoding="utf-8")
    pt = subprocess.run(["ccx", "astra_thermal"], cwd=str(fea_dir), capture_output=True, text=True, timeout=90)
    if pt.returncode != 0 or not (fea_dir / "astra_thermal.frd").exists():
        raise RuntimeError(f"CalculiX Astra thermal FEA failed:\n{pt.stdout[-1000:]}\n{pt.stderr[-1000:]}")
    t_res = _parse_calculix_frd(fea_dir / "astra_thermal.frd")
    t_map = t_res["temp_steps"][-1][1]

    peak_hot_wall_k = max((t_map.get(n, 300.0) for n in hot_nodes), default=300.0)
    peak_jacket_k = max((t_map.get(n, 300.0) for n in jac_nodes), default=300.0)

    # --- 2. STRUCTURAL STATIC MEOP FEA (1.25x Pc + 1.25x Coolant Channel Pressure) ---
    p_gas_p = np.array(prof["p_gas_pa"]) * 1.25
    p_cool_max_pa = p_bal["fuel_pump_discharge_mpa"] * 1e6 * 1.25

    dload_lines = ["*DLOAD"]
    for eid, fid, zm in hot_faces:
        dload_lines.append(f"{eid}, P{fid}, {float(np.interp(zm, x_p_m, p_gas_p)):.1f}")

    struct_inp = (
        mesh_inp
        + "*MATERIAL, NAME=CUCRZR\n*ELASTIC\n128.0e9, 0.34\n*DENSITY\n8900.0\n"
        + f"*MATERIAL, NAME=CUCRZR_RIB\n*ELASTIC\n{128.0e9 * rib_frac:.3e}, 0.34\n*DENSITY\n{8900.0 * rib_frac:.1f}\n"
        + "*MATERIAL, NAME=INCONEL718\n*ELASTIC\n200.0e9, 0.29\n*DENSITY\n8190.0\n"
        + "*SOLID SECTION, ELSET=EHOT, MATERIAL=CUCRZR\n"
        + "*SOLID SECTION, ELSET=ERIB, MATERIAL=CUCRZR_RIB\n"
        + "*SOLID SECTION, ELSET=EJAC, MATERIAL=INCONEL718\n"
        + "*BOUNDARY\nNCLAMP, 2, 2, 0.0\n"
        + "*STEP\n*STATIC\n"
        + "\n".join(dload_lines) + "\n"
        + "*NODE FILE\nU\n*EL FILE\nS\n*END STEP\n"
    )
    (fea_dir / "astra_struct.inp").write_text(struct_inp, encoding="utf-8")
    ps = subprocess.run(["ccx", "astra_struct"], cwd=str(fea_dir), capture_output=True, text=True, timeout=90)
    if ps.returncode != 0 or not (fea_dir / "astra_struct.frd").exists():
        raise RuntimeError(f"CalculiX Astra structural FEA failed:\n{ps.stdout[-1000:]}\n{ps.stderr[-1000:]}")
    s_res = _parse_calculix_frd(fea_dir / "astra_struct.frd")
    vm_map = s_res["von_mises"]

    # Inconel 718 closeout jacket hoop + CalculiX Von Mises check (sy_In718 = 1030 MPa at <600K)
    clamp_set = set(clamp_nodes)
    jac_vm_list = [vm_map[n] / 1e6 for n in jac_nodes if n in vm_map and n not in clamp_set]
    ccx_jac_vm = float(np.percentile(jac_vm_list, 99.0)) if jac_vm_list else 10.0
    # Add direct coolant channel internal pressure hoop load carried by Inconel 718 closeout jacket
    r_j_in = (params.chamber_inner_diameter_mm / 2.0 + tw + h_ch) * 1e-3
    jacket_cool_hoop_mpa = (p_cool_max_pa * r_j_in / (t_jac * 1e-3)) / 1e6
    peak_jacket_vm_mpa = max(ccx_jac_vm, jacket_cool_hoop_mpa)
    jacket_fos = 1030.0 / max(peak_jacket_vm_mpa, 0.1)

    # CuCrZr cooling channel hot-wall fixed-beam bending stress under coolant-to-chamber ΔP (Huzel & Huang)
    dp_channel_pa = max(1e5, p_cool_max_pa - params.pc_mpa * 1e6)
    w_ch_max_m = max(cyc["regen_cooling"]["throat_channel_width_mm"] * 1.6, 1.5) * 1e-3
    hot_wall_bend_mpa = (0.5 * dp_channel_pa * ((w_ch_max_m / (tw * 1e-3)) ** 2)) / 1e6
    # CuCrZr hot-state yield strength degrades gently from 320 MPa at 300 K to ~220 MPa at 800 K
    sy_cucrzr_hot = max(120.0, 340.0 - 0.16 * max(0.0, peak_hot_wall_k - 300.0))
    rib_fos = sy_cucrzr_hot / max(hot_wall_bend_mpa, 0.1)

    # Render thermal & structural cutaway PNGs
    th_png = fea_dir / "astra_fea_thermal_steady.png"
    st_png = fea_dir / "astra_fea_stress_meop.png"
    _render_astra_fea_plots(pts, tris, vm_map, t_map, prof, peak_hot_wall_k, peak_jacket_k, jacket_fos, rib_fos, th_png, st_png)

    summary = {
        "solver": "Gmsh 4.12 + CalculiX 2.21 (Steady-State Regen Thermal + MEOP Structural)",
        "node_count": int(len(pts)),
        "element_count": int(len(tris)),
        "structural": {
            "meop_chamber_mpa": round(params.pc_mpa * 1.25, 3),
            "meop_coolant_mpa": round(p_cool_max_pa / 1e6, 3),
            "peak_jacket_vm_mpa": round(peak_jacket_vm_mpa, 1),
            "jacket_fos": round(jacket_fos, 2),
            "hot_wall_bend_mpa": round(hot_wall_bend_mpa, 1),
            "cucrzr_rib_fos": round(rib_fos, 2),
            "stress_png": str(st_png),
        },
        "thermal_steady": {
            "peak_hot_wall_k": round(peak_hot_wall_k, 1),
            "peak_jacket_k": round(peak_jacket_k, 1),
            "thermal_png": str(th_png),
        },
        "vv_measurements": {
            "AV-23": round(jacket_fos, 2),
            "AV-24": round(rib_fos, 2),
            "AV-25": round(peak_hot_wall_k, 1),
            "AV-26": round(peak_jacket_k, 1),
        },
    }
    (fea_dir / "fea_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def _render_astra_fea_plots(
    pts: np.ndarray, tris: np.ndarray, vm_map: dict[int, float], t_map: dict[int, float],
    prof: dict[str, Any], peak_hot_k: float, peak_jac_k: float, jac_fos: float, rib_fos: float,
    th_png: Path, st_png: Path,
) -> None:
    z_mm, r_mm = pts[:, 1] * 1000.0, pts[:, 0] * 1000.0
    vm_mpa = np.array([vm_map.get(i + 1, 0.0) / 1e6 for i in range(len(pts))])
    t_vals = np.array([t_map.get(i + 1, 300.0) for i in range(len(pts))])
    tri_t = mtri.Triangulation(z_mm, r_mm, tris)
    tri_b = mtri.Triangulation(z_mm, -r_mm, tris)

    # 1. Steady-state Thermal Cutaway + 1D Axial Profiles (Twg, Tbulk, q'')
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.5, 7.2), gridspec_kw={"height_ratios": [1.6, 1.2]}, dpi=150)
    fig.patch.set_facecolor("#0f172a")
    ax1.set_facecolor("#0b1120")
    tc = ax1.tripcolor(tri_t, t_vals, shading="gouraud", cmap="inferno", vmin=115.0, vmax=max(650.0, float(np.max(t_vals))))
    ax1.tripcolor(tri_b, t_vals, shading="gouraud", cmap="inferno", vmin=115.0, vmax=max(650.0, float(np.max(t_vals))))
    cb = fig.colorbar(tc, ax=ax1, pad=0.02)
    cb.set_label("Steady Temperature [K]", color="#e2e8f0")
    cb.ax.yaxis.set_tick_params(color="#94a3b8")
    plt.setp(plt.getp(cb.ax.axes, "yticklabels"), color="#cbd5e1")
    ax1.set_title(
        f"Astra-25 CalculiX Steady-State Regen Thermal FEA — Throat CuCrZr Peak={peak_hot_k:.0f} K | Inconel Jacket={peak_jac_k:.0f} K",
        color="#f8fafc", fontsize=11.5, fontweight="bold", pad=10,
    )
    ax1.set_ylabel("Radius r [mm]", color="#cbd5e1")
    ax1.set_aspect("equal", adjustable="box")
    ax1.tick_params(colors="#94a3b8")

    ax2.set_facecolor("#0b1120")
    ax2.plot(prof["x_mm"], prof["t_wg_k"], color="#f97316", lw=2.2, label="Hot-Gas Wall Twg [K]")
    ax2.plot(prof["x_mm"], prof["t_bulk_k"], color="#38bdf8", lw=2.2, label="Supercritical CH4 Coolant Tbulk [K]")
    ax2.axhline(850.0, color="#ef4444", ls="--", lw=1.1, label="CuCrZr Wall Limit (850 K)")
    ax2.set_xlabel("Axial Position x [mm] (Counter-Flow: Coolant Enters Nozzle -> Exits at x=0 to Turbine)", color="#cbd5e1")
    ax2.set_ylabel("Temperature [K]", color="#cbd5e1")
    ax2.grid(color="#1e293b", ls="--", alpha=0.7)
    ax2.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f8fafc", loc="upper right", fontsize=9)
    ax2.tick_params(colors="#94a3b8")
    for sp in list(ax1.spines.values()) + list(ax2.spines.values()):
        sp.set_color("#334155")
    plt.tight_layout()
    fig.savefig(str(th_png), dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)

    # 2. Structural MEOP Stress Cutaway
    fig, ax = plt.subplots(figsize=(12.5, 5.0), dpi=150)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#0b1120")
    vmax_s = max(50.0, float(np.percentile(vm_mpa, 99.0)))
    sc = ax.tripcolor(tri_t, vm_mpa, shading="gouraud", cmap="viridis", vmin=0.0, vmax=vmax_s)
    ax.tripcolor(tri_b, vm_mpa, shading="gouraud", cmap="viridis", vmin=0.0, vmax=vmax_s)
    cb2 = fig.colorbar(sc, ax=ax, pad=0.02)
    cb2.set_label("Von Mises Stress [MPa] at 1.25x MEOP", color="#e2e8f0")
    cb2.ax.yaxis.set_tick_params(color="#94a3b8")
    plt.setp(plt.getp(cb2.ax.axes, "yticklabels"), color="#cbd5e1")
    ax.set_title(
        f"Astra-25 CalculiX MEOP Structural FEA — Inconel 718 Jacket FoS={jac_fos:.2f} | CuCrZr Channel Rib FoS={rib_fos:.2f}",
        color="#f8fafc", fontsize=11.5, fontweight="bold", pad=10,
    )
    ax.set_xlabel("Axial Position x [mm]", color="#cbd5e1")
    ax.set_ylabel("Radius r [mm]", color="#cbd5e1")
    ax.set_aspect("equal", adjustable="box")
    ax.tick_params(colors="#94a3b8")
    for sp in ax.spines.values():
        sp.set_color("#334155")
    plt.tight_layout()
    fig.savefig(str(st_png), dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
