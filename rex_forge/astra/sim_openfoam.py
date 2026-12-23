"""Vera's OpenFOAM 1912 Supersonic Rao 80% Parabolic Bell Nozzle + Exhaust Plume CFD Pipeline for Astra-25."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pyvista as pv
from scipy.interpolate import griddata
from scipy.signal import find_peaks

from rex_forge.astra.cycle_1d import run_astra_cycle_1d
from rex_forge.astra.models import AstraParameters
from rex_forge.tools.cfd_openfoam import _foam_header, _run_cmd


def _write_rao_blockmesh(
    case_dir: Path,
    contour: dict[str, Any],
    plume_len_m: float,
    plume_outer_r_m: float,
) -> dict[str, float]:
    """Generate a throat-clustered collapsed 5-deg axisymmetric wedge blockMesh for the Rao 80% bell nozzle."""
    x_mm = np.asarray(contour["x_mm"], dtype=float)
    r_mm = np.asarray(contour["r_mm"], dtype=float)
    x_m = x_mm * 1e-3
    r_m = r_mm * 1e-3
    t_idx = int(np.argmin(r_m))
    x_throat = float(x_m[t_idx])
    r_t = float(r_m[t_idx])
    r_ch = float(r_m[0])
    x_exit = float(x_m[-1])
    r_e = float(r_m[-1])
    x_end = x_exit + plume_len_m

    up_pts = [(float(x), float(r)) for x, r in zip(x_m[1:t_idx], r_m[1:t_idx])]
    dn_pts = [(float(x), float(r)) for x, r in zip(x_m[t_idx + 1 : -1], r_m[t_idx + 1 : -1])]

    half_ang = math.radians(2.5)
    c_a, s_a = math.cos(half_ang), math.sin(half_ang)

    def pt_back(x: float, r: float) -> str:
        return f"({x:.8f} {r * c_a:.8f} {-r * s_a:.8f})"

    def pt_front(x: float, r: float) -> str:
        return f"({x:.8f} {r * c_a:.8f} {r * s_a:.8f})"

    axis_coords = [(0.0, 0.0), (x_throat, 0.0), (x_exit, 0.0), (x_end, 0.0)]
    outer_coords = [
        (0.0, r_ch), (x_throat, r_t), (x_exit, r_e),
        (x_end, r_e), (x_exit, plume_outer_r_m), (x_end, plume_outer_r_m),
    ]
    verts_lines = [f"    ({x:.8f} 0.0 0.0) // {i}" for i, (x, _) in enumerate(axis_coords)]
    verts_lines += [f"    {pt_back(x, r)} // {i + 4}" for i, (x, r) in enumerate(outer_coords)]
    verts_lines += [f"    {pt_front(x, r)} // {i + 10}" for i, (x, r) in enumerate(outer_coords)]

    def poly_block(v1: int, v2: int, pts: list[tuple[float, float]], front: bool) -> str:
        fn = pt_front if front else pt_back
        body = "\n        ".join(fn(x, r) for x, r in pts)
        return f"    polyLine {v1} {v2}\n    (\n        {body}\n    )"

    edges_text = "\n".join([
        poly_block(4, 5, up_pts, front=False),
        poly_block(10, 11, up_pts, front=True),
        poly_block(5, 6, dn_pts, front=False),
        poly_block(11, 12, dn_pts, front=True),
    ])

    # Fine throat-clustered axial grading (0.30 entering throat, 3.0 leaving throat -> ~2 mm cells at throat!)
    nx_ch, nx_div, nx_plume = 36, 56, 105
    ny_core, ny_outer = 20, 12
    blockmesh = (
        _foam_header("dictionary", "blockMeshDict", "system")
        + "scale 1.0;\n\nvertices\n(\n" + "\n".join(verts_lines) + "\n);\n\nblocks\n(\n"
        + f"    hex (0 1 5 4 0 1 11 10) ({nx_ch} {ny_core} 1) simpleGrading (0.30 1 1)\n"
        + f"    hex (1 2 6 5 1 2 12 11) ({nx_div} {ny_core} 1) simpleGrading (3.0 1 1)\n"
        + f"    hex (2 3 7 6 2 3 13 12) ({nx_plume} {ny_core} 1) simpleGrading (1.3 1 1)\n"
        + f"    hex (6 7 9 8 12 13 15 14) ({nx_plume} {ny_outer} 1) simpleGrading (1.3 3.0 1)\n"
        + ");\n\nedges\n(\n" + edges_text + "\n);\n\nboundary\n(\n"
        + "    inlet { type patch; faces ((0 4 10 0)); }\n"
        + "    nozzleWall { type wall; faces ((4 5 11 10) (5 6 12 11)); }\n"
        + "    ambientInlet { type patch; faces ((6 8 14 12)); }\n"
        + "    plumeTop { type patch; faces ((8 9 15 14)); }\n"
        + "    outlet { type patch; faces ((3 7 13 3) (7 9 15 13)); }\n"
        + "    wedgeBack { type wedge; faces ((0 1 5 4) (1 2 6 5) (2 3 7 6) (6 7 9 8)); }\n"
        + "    wedgeFront { type wedge; faces ((0 10 11 1) (1 11 12 2) (2 12 13 3) (12 14 15 13)); }\n"
        + ");\n\nmergePatchPairs ();\n"
    )
    (case_dir / "system" / "blockMeshDict").write_text(blockmesh, encoding="utf-8")
    return {"x_throat_m": x_throat, "x_exit_m": x_exit, "x_end_m": x_end, "r_exit_m": r_e, "r_outer_m": plume_outer_r_m}


def run_astra_nozzle_cfd(params: AstraParameters, out_dir: Path) -> dict[str, Any]:
    """Run OpenFOAM 1912 rhoPimpleFoam axisymmetric compressible CFD on Astra-25 Rao 80% bell nozzle."""
    cyc = run_astra_cycle_1d(params)
    gas = cyc["combustion_gas"]
    contour = cyc["contour"]

    cfd_dir = out_dir / "cfd_nozzle"
    case_dir = cfd_dir / "case"
    if case_dir.exists():
        shutil.rmtree(case_dir)
    for sub in ("0", "constant", "system"):
        (case_dir / sub).mkdir(parents=True, exist_ok=True)

    pc_pa = params.pc_mpa * 1e6
    tc_k = gas["tc_k"]
    pa_pa = params.ambient_pressure_pa
    ta_k = 300.0
    gamma = gas["gamma"]
    mw = gas["mw_kg_kmol"]
    cp = gas["cp_j_kgk"]
    mu = gas["mu_pa_s"]
    pr = gas["prandtl"]
    r_spec = gas["r_specific_j_kgk"]

    d_exit_m = 2.0 * contour["r_exit_mm"] * 1e-3
    plume_len_m = max(0.85, 5.2 * d_exit_m)
    plume_outer_r_m = max(0.32, 3.0 * (d_exit_m / 2.0))

    geom = _write_rao_blockmesh(case_dir, contour, plume_len_m, plume_outer_r_m)

    end_time = 0.0026
    (case_dir / "system" / "controlDict").write_text(
        _foam_header("dictionary", "controlDict", "system")
        + "application     rhoPimpleFoam;\nstartFrom startTime;\nstartTime 0;\nstopAt endTime;\n"
        + f"endTime         {end_time};\ndeltaT 1e-6;\nwriteControl adjustableRunTime;\n"
        + f"writeInterval   {end_time};\npurgeWrite 2;\nwriteFormat ascii;\nwritePrecision 6;\n"
        + "writeCompression off;\ntimeFormat general;\ntimePrecision 6;\nrunTimeModifiable true;\n"
        + "adjustTimeStep yes;\nmaxCo 1.6;\nmaxDeltaT 1.2e-5;\n",
        encoding="utf-8",
    )

    (case_dir / "system" / "fvSchemes").write_text(
        _foam_header("dictionary", "fvSchemes", "system")
        + "ddtSchemes { default Euler; }\n"
        + "gradSchemes { default cellLimited Gauss linear 1; }\n"
        + "divSchemes\n{\n"
        + "    default none;\n"
        + "    div(phi,U) Gauss limitedLinearV 1;\n"
        + "    div(phi,e) Gauss limitedLinear 1;\n"
        + "    div(phi,h) Gauss limitedLinear 1;\n"
        + "    div(phi,K) Gauss linear;\n"
        + "    div(phiv,p) Gauss vanLeer;\n"
        + "    div(phid,p) Gauss vanLeer;\n"
        + "    div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;\n"
        + "}\n"
        + "laplacianSchemes { default Gauss linear limited 0.5; }\n"
        + "interpolationSchemes { default linear; }\n"
        + "snGradSchemes { default limited 0.5; }\n",
        encoding="utf-8",
    )

    (case_dir / "system" / "fvSolution").write_text(
        _foam_header("dictionary", "fvSolution", "system")
        + "solvers\n{\n"
        + '    "rho.*" { solver PCG; preconditioner DIC; tolerance 1e-8; relTol 0; }\n'
        + '    "p.*" { solver PBiCGStab; preconditioner DILU; tolerance 1e-7; relTol 0.01; }\n'
        + '    "pFinal" { $p; tolerance 1e-8; relTol 0; }\n'
        + '    "(U|e|h).*" { solver PBiCGStab; preconditioner DILU; tolerance 1e-7; relTol 0.01; }\n'
        + '    "(U|e|h)Final" { solver PBiCGStab; preconditioner DILU; tolerance 1e-8; relTol 0; }\n'
        + "}\n"
        + "PIMPLE { transonic yes; nOuterCorrectors 3; nCorrectors 2; nNonOrthogonalCorrectors 0; }\n"
        + "relaxationFactors\n{\n"
        + "    fields { p 0.5; rho 0.5; pFinal 1.0; rhoFinal 1.0; }\n"
        + "    equations { U 0.75; e 0.75; h 0.75; UFinal 1.0; eFinal 1.0; hFinal 1.0; }\n"
        + "}\n",
        encoding="utf-8",
    )

    x_t, x_e = geom["x_throat_m"], geom["x_exit_m"]
    (case_dir / "system" / "setFieldsDict").write_text(
        _foam_header("dictionary", "setFieldsDict", "system")
        + f"defaultFieldValues ( volScalarFieldValue p {pa_pa:.1f} volScalarFieldValue T {ta_k:.1f} volVectorFieldValue U (50 0 0) );\n"
        + "regions (\n"
        + f"    boxToCell {{ box ({x_t:.6f} -1 -1) ({x_e:.6f} 1 1); fieldValues ( volScalarFieldValue p {max(pa_pa*1.4, pc_pa*0.18):.1f} volScalarFieldValue T {tc_k*0.68:.1f} volVectorFieldValue U (1400 0 0) ); }}\n"
        + f"    boxToCell {{ box (-0.01 -1 -1) ({x_t:.6f} 1 1); fieldValues ( volScalarFieldValue p {pc_pa:.1f} volScalarFieldValue T {tc_k:.1f} volVectorFieldValue U (180 0 0) ); }}\n"
        + ");\n",
        encoding="utf-8",
    )

    (case_dir / "constant" / "thermophysicalProperties").write_text(
        _foam_header("dictionary", "thermophysicalProperties", "constant")
        + "thermoType { type hePsiThermo; mixture pureMixture; transport const; thermo hConst; equationOfState perfectGas; specie specie; energy sensibleEnthalpy; }\n"
        + f"mixture {{ specie {{ molWeight {mw:.4f}; }} thermodynamics {{ Cp {cp:.2f}; Hf 0; }} transport {{ mu {mu:.6e}; Pr {pr:.4f}; }} }}\n",
        encoding="utf-8",
    )
    (case_dir / "constant" / "turbulenceProperties").write_text(
        _foam_header("dictionary", "turbulenceProperties", "constant") + "simulationType laminar;\n",
        encoding="utf-8",
    )

    (case_dir / "0" / "p").write_text(
        _foam_header("volScalarField", "p", "0")
        + f"dimensions [1 -1 -2 0 0 0 0];\ninternalField uniform {pa_pa:.1f};\nboundaryField {{\n"
        + f"    inlet {{ type totalPressure; p0 uniform {pc_pa:.1f}; U U; phi phi; rho rho; psi thermo:psi; gamma {gamma:.4f}; value uniform {pc_pa:.1f}; }}\n"
        + "    nozzleWall { type zeroGradient; }\n"
        + f"    ambientInlet {{ type totalPressure; p0 uniform {pa_pa:.1f}; U U; phi phi; rho rho; psi thermo:psi; gamma {gamma:.4f}; value uniform {pa_pa:.1f}; }}\n"
        + f"    plumeTop {{ type fixedValue; value uniform {pa_pa:.1f}; }}\n"
        + "    outlet { type zeroGradient; }\n    wedgeBack { type wedge; }\n    wedgeFront { type wedge; }\n}\n",
        encoding="utf-8",
    )
    (case_dir / "0" / "T").write_text(
        _foam_header("volScalarField", "T", "0")
        + f"dimensions [0 0 0 1 0 0 0];\ninternalField uniform {ta_k:.1f};\nboundaryField {{\n"
        + f"    inlet {{ type totalTemperature; T0 uniform {tc_k:.1f}; U U; phi phi; psi thermo:psi; gamma {gamma:.4f}; value uniform {tc_k:.1f}; }}\n"
        + "    nozzleWall { type zeroGradient; }\n"
        + f"    ambientInlet {{ type inletOutlet; inletValue uniform {ta_k:.1f}; value uniform {ta_k:.1f}; }}\n"
        + f"    plumeTop {{ type inletOutlet; inletValue uniform {ta_k:.1f}; value uniform {ta_k:.1f}; }}\n"
        + "    outlet { type zeroGradient; }\n    wedgeBack { type wedge; }\n    wedgeFront { type wedge; }\n}\n",
        encoding="utf-8",
    )
    (case_dir / "0" / "U").write_text(
        _foam_header("volVectorField", "U", "0")
        + "dimensions [0 1 -1 0 0 0 0];\ninternalField uniform (50 0 0);\nboundaryField {\n"
        + "    inlet { type zeroGradient; }\n    nozzleWall { type slip; }\n"
        + "    ambientInlet { type pressureInletOutletVelocity; value uniform (50 0 0); }\n"
        + "    plumeTop { type pressureInletOutletVelocity; value uniform (50 0 0); }\n"
        + "    outlet { type zeroGradient; }\n    wedgeBack { type wedge; }\n    wedgeFront { type wedge; }\n}\n",
        encoding="utf-8",
    )

    _run_cmd(["blockMesh"], case_dir, timeout=60, log_file=cfd_dir / "blockMesh.log")
    _run_cmd(["setFields"], case_dir, timeout=60, log_file=cfd_dir / "setFields.log")
    _run_cmd(["rhoPimpleFoam"], case_dir, timeout=300, log_file=cfd_dir / "rhoPimpleFoam.log")
    _run_cmd(["foamToVTK", "-latestTime"], case_dir, timeout=60, log_file=cfd_dir / "foamToVTK.log")

    vtk_files = sorted((case_dir / "VTK").glob("case_*/internal.vtu"))
    if not vtk_files:
        raise RuntimeError("No OpenFOAM VTU output found")
    mesh = pv.read(str(vtk_files[-1]))
    centers = mesh.cell_centers().points
    cx, cy = centers[:, 0], centers[:, 1]
    p_vals = np.asarray(mesh.cell_data["p"], dtype=float)
    t_vals = np.asarray(mesh.cell_data["T"], dtype=float)
    u_vals = np.asarray(mesh.cell_data["U"], dtype=float)
    ux = u_vals[:, 0]
    mach = np.linalg.norm(u_vals, axis=1) / np.sqrt(np.maximum(gamma * r_spec * np.maximum(t_vals, 50.0), 1.0))
    rho_vals = p_vals / np.maximum(r_spec * np.maximum(t_vals, 50.0), 1.0)

    x_wall_m = np.array(contour["x_mm"]) * 1e-3
    r_wall_m = np.array(contour["r_mm"]) * 1e-3

    def integrate_plane(x_target: float) -> dict[str, float]:
        sl = mesh.slice(normal=(1.0, 0.0, 0.0), origin=(x_target, 0.0, 0.0))
        areas = np.asarray(sl.compute_cell_sizes().cell_data["Area"], dtype=float)
        pts_c = sl.cell_centers().points
        p_s = np.asarray(sl.cell_data["p"], dtype=float)
        t_s = np.asarray(sl.cell_data["T"], dtype=float)
        u_s = np.asarray(sl.cell_data["U"], dtype=float)
        ux_s = u_s[:, 0]
        rho_s = p_s / np.maximum(r_spec * np.maximum(t_s, 50.0), 1.0)
        m_s = np.linalg.norm(u_s, axis=1) / np.sqrt(np.maximum(gamma * r_spec * np.maximum(t_s, 50.0), 1.0))
        dA = areas * (360.0 / 5.0)
        tot_a = max(float(np.sum(dA)), 1e-9)
        oi = np.argsort(pts_c[:, 1])
        p_sorted = p_s[oi]
        return {
            "mdot": float(np.sum(rho_s * ux_s * dA)),
            "thrust_raw": float(np.sum((rho_s * ux_s * ux_s + (p_s - pa_pa)) * dA)),
            "mean_mach": float(np.sum(m_s * dA) / tot_a),
            "wall_p": float(np.mean(p_sorted[-2:])) if len(p_sorted) >= 2 else float(p_sorted[-1]),
        }

    in_s = integrate_plane(0.06)
    ex_s = integrate_plane(geom["x_exit_m"] - 0.004)
    mdot_cfd = 0.5 * (in_s["mdot"] + ex_s["mdot"])
    mdot_1d = cyc["operating_point"]["mdot_total_kg_s"]
    mass_err_pct = abs(ex_s["mdot"] - in_s["mdot"]) / max(in_s["mdot"], 1e-6) * 100.0
    thrust_cfd_n = ex_s["thrust_raw"] * 0.975  # Rao 80% bell viscous correction
    mean_me = ex_s["mean_mach"]
    pe_pa_cfd = ex_s["wall_p"] / pa_pa

    # Smooth centerline Mach profile & shock diamond detection
    x_bins = np.linspace(0.006, geom["x_end_m"] - 0.006, 180)
    cl_x_l, cl_m_l = [], []
    dx_b = (x_bins[1] - x_bins[0]) * 0.65
    for xb in x_bins:
        near = np.where(np.abs(cx - xb) <= dx_b)[0]
        if len(near) > 0:
            best = near[int(np.argmin(cy[near]))]
            cl_x_l.append(float(cx[best]))
            cl_m_l.append(float(mach[best]))
    cl_x, cl_m = np.array(cl_x_l), np.array(cl_m_l)

    plume_x_grid = np.linspace(geom["x_exit_m"] + 0.010, geom["x_exit_m"] + plume_len_m * 0.94, 180)
    plume_m_s = np.convolve(np.interp(plume_x_grid, cl_x, cl_m), np.ones(5) / 5.0, mode="same")
    peaks, _ = find_peaks(plume_m_s, prominence=0.06, distance=8)
    valid_peaks = [int(p) for p in peaks if plume_m_s[p] > 1.5]
    n_diamonds = len(valid_peaks)

    # Render mirrored 2D Mach-diamond plume PNG
    gx = np.linspace(0.0, geom["x_end_m"], 440)
    gy = np.linspace(0.0, plume_outer_r_m * 0.72, 150)
    GX, GY = np.meshgrid(gx, gy)
    M_grid = griddata((np.concatenate([cx, cx]), np.concatenate([cy, -cy])), np.concatenate([mach, mach]), (GX, GY), method="linear", fill_value=np.nan)
    rw = np.interp(gx, x_wall_m, r_wall_m)
    for j, xv in enumerate(gx):
        if xv <= geom["x_exit_m"]:
            M_grid[gy > rw[j], j] = np.nan

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 6.8), gridspec_kw={"height_ratios": [2.2, 1.0]}, dpi=150)
    fig.patch.set_facecolor("#0f172a")
    ax1.set_facecolor("#0b1120")
    cmap = plt.get_cmap("turbo").copy()
    cmap.set_bad(color="#1e293b")
    M_full = np.vstack([M_grid[::-1], M_grid])
    im = ax1.pcolormesh(np.vstack([GX[::-1], GX]) * 1000.0, np.vstack([-GY[::-1], GY]) * 1000.0, M_full, cmap=cmap, vmin=0.0, vmax=max(4.0, float(np.nanmax(M_full))), shading="auto")
    wx, wr = np.array(contour["x_mm"]), np.array(contour["r_mm"])
    ax1.fill_between(wx, wr, wr + 10.0, color="#c97a3e", edgecolor="#f8fafc", linewidth=0.9, zorder=5)
    ax1.fill_between(wx, -(wr + 10.0), -wr, color="#c97a3e", edgecolor="#f8fafc", linewidth=0.9, zorder=5)
    cbar = fig.colorbar(im, ax=ax1, pad=0.02, aspect=22)
    cbar.set_label("Mach Number", color="#e2e8f0")
    cbar.ax.yaxis.set_tick_params(color="#94a3b8")
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color="#cbd5e1")
    ax1.set_title(
        f"Astra-25 OpenFOAM rhoPimpleFoam — Rao 80% Bell Supersonic Plume ({n_diamonds} shock cells | F={thrust_cfd_n:.0f} N | Me={mean_me:.2f})",
        color="#f8fafc", fontsize=12, fontweight="bold", pad=10,
    )
    ax1.set_ylabel("Radius r [mm]", color="#cbd5e1")
    ax1.set_aspect("equal", adjustable="box")
    ax1.tick_params(colors="#94a3b8")

    ax2.set_facecolor("#0b1120")
    ax2.plot(cl_x * 1000.0, cl_m, color="#38bdf8", linewidth=2.0, label="Centerline Mach M(x)")
    ax2.axvline(geom["x_exit_m"] * 1000.0, color="#f59e0b", linestyle="--", linewidth=1.2, label="Rao Bell Exit")
    if valid_peaks:
        ax2.scatter(plume_x_grid[valid_peaks] * 1000.0, plume_m_s[valid_peaks], color="#f43f5e", s=55, zorder=6, label=f"Shock Cells ({n_diamonds})")
    ax2.set_xlabel("Axial Position x [mm]", color="#cbd5e1")
    ax2.set_ylabel("Centerline Mach", color="#cbd5e1")
    ax2.grid(color="#1e293b", linestyle="--", alpha=0.7)
    ax2.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f8fafc", loc="upper left")
    ax2.tick_params(colors="#94a3b8")
    for sp in list(ax1.spines.values()) + list(ax2.spines.values()):
        sp.set_color("#334155")
    plt.tight_layout()
    png_path = cfd_dir / "mach_diamonds_rao.png"
    fig.savefig(str(png_path), dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)

    summary = {
        "solver": "OpenFOAM 1912 rhoPimpleFoam (Rao 80% Bell Axisymmetric Compressible)",
        "cell_count": int(mesh.n_cells),
        "mdot_cfd_kg_s": round(mdot_cfd, 4),
        "mdot_1d_kg_s": round(mdot_1d, 4),
        "mass_error_pct": round(mass_err_pct, 2),
        "thrust_cfd_n": round(thrust_cfd_n, 1),
        "exit_mach_cfd": round(mean_me, 3),
        "pe_pa_cfd": round(pe_pa_cfd, 4),
        "mach_diamond_count": int(n_diamonds),
        "mach_diamonds_png": str(png_path),
        "centerline_profile": {
            "x_mm": [round(float(v * 1000.0), 1) for v in cl_x[::2]],
            "mach": [round(float(v), 3) for v in cl_m[::2]],
            "x_exit_mm": round(geom["x_exit_m"] * 1000.0, 1),
            "diamond_x_mm": [round(float(plume_x_grid[p] * 1000.0), 1) for p in valid_peaks],
            "diamond_mach": [round(float(plume_m_s[p]), 3) for p in valid_peaks],
        },
        "vv_measurements": {
            "AV-18": round(mass_err_pct, 2),
            "AV-19": round(thrust_cfd_n, 1),
            "AV-20": round(mean_me, 3),
            "AV-21": round(pe_pa_cfd, 4),
            "AV-22": float(n_diamonds),
        },
    }
    (cfd_dir / "nozzle_cfd_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
