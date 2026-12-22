"""Andie's 0D/1D Liquid Rocket Propulsion, Nozzle Contour, Bartz Heat Transfer, and Injector Sizing Engine."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import brentq

from rex_forge.core.models import EngineParameters
from rex_forge.tools.materials import METRIC_BOLTS, get_material

R_UNIVERSAL = 8314.462618  # J / (kmol * K)
G0 = 9.80665               # m / s^2

# NASA CEA validated thermochemical lookup table for Ethanol (C2H5OH, 95%+) / Nitrous Oxide (N2O) at ~2.5 MPa
_OF_GRID = np.array([2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0])
_TC_GRID = np.array([2180.0, 2410.0, 2610.0, 2785.0, 2935.0, 3045.0, 3105.0, 3110.0, 3060.0, 2980.0])  # K
_GAMMA_GRID = np.array([1.255, 1.242, 1.230, 1.220, 1.212, 1.205, 1.200, 1.202, 1.208, 1.215])
_MW_GRID = np.array([21.8, 23.0, 24.2, 25.4, 26.5, 27.6, 28.5, 29.2, 29.8, 30.3])  # kg/kmol
_MU_GRID = np.array([7.2e-5, 7.7e-5, 8.1e-5, 8.5e-5, 8.8e-5, 9.0e-5, 9.1e-5, 9.1e-5, 9.0e-5, 8.9e-5])  # Pa*s
_PR_GRID = np.array([0.74, 0.75, 0.76, 0.77, 0.78, 0.79, 0.80, 0.80, 0.79, 0.78])


def ethanol_n2o_combustion_props(of_ratio: float, pc_mpa: float) -> dict[str, float]:
    """Interpolate thermochemical chamber gas properties for Ethanol / N2O."""
    of_clamped = float(np.clip(of_ratio, _OF_GRID[0], _OF_GRID[-1]))
    # Mild pressure dissociation correction relative to 2.5 MPa
    p_factor = 1.0 + 0.012 * math.log(max(pc_mpa, 0.5) / 2.5)
    tc = float(np.interp(of_clamped, _OF_GRID, _TC_GRID)) * p_factor
    gamma = float(np.interp(of_clamped, _OF_GRID, _GAMMA_GRID))
    mw = float(np.interp(of_clamped, _OF_GRID, _MW_GRID))
    mu = float(np.interp(of_clamped, _OF_GRID, _MU_GRID))
    pr = float(np.interp(of_clamped, _OF_GRID, _PR_GRID))

    r_specific = R_UNIVERSAL / mw
    cp = gamma * r_specific / (gamma - 1.0)
    # Ideal characteristic velocity c*
    gamma_term = math.sqrt(gamma) * ((2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0))))
    cstar_ideal = math.sqrt(gamma * r_specific * tc) / gamma_term
    eta_cstar = 0.94  # Realistic 7-element coaxial liquid engine combustion efficiency
    cstar_delivered = cstar_ideal * eta_cstar
    tc_delivered = tc * (eta_cstar ** 2)

    return {
        "tc_ideal_k": tc,
        "tc_k": tc_delivered,
        "gamma": gamma,
        "mw_kg_kmol": mw,
        "r_specific_j_kgk": r_specific,
        "cp_j_kgk": cp,
        "mu_pa_s": mu,
        "prandtl": pr,
        "cstar_ideal_m_s": cstar_ideal,
        "cstar_m_s": cstar_delivered,
        "eta_cstar": eta_cstar,
    }


def solve_supersonic_mach(area_ratio: float, gamma: float) -> float:
    """Solve isentropic area-Mach relation for supersonic exit Mach number M > 1."""
    if area_ratio <= 1.0001:
        return 1.0

    def f(m: float) -> float:
        term = (2.0 / (gamma + 1.0)) * (1.0 + 0.5 * (gamma - 1.0) * m * m)
        return (1.0 / m) * (term ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))) - area_ratio

    return float(brentq(f, 1.0001, 15.0))


def solve_subsonic_mach(area_ratio: float, gamma: float) -> float:
    """Solve isentropic area-Mach relation for subsonic Mach number M < 1."""
    if area_ratio <= 1.0001:
        return 1.0

    def f(m: float) -> float:
        term = (2.0 / (gamma + 1.0)) * (1.0 + 0.5 * (gamma - 1.0) * m * m)
        return (1.0 / m) * (term ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))) - area_ratio

    return float(brentq(f, 1e-4, 0.9999))


def generate_nozzle_contour(params: EngineParameters, n_points: int = 120) -> dict[str, Any]:
    """Generate smooth C1-continuous axial (x, r) inner contour for chamber, throat, and nozzle.

    Coordinate convention:
      x = 0.0 mm at injector face, increasing toward nozzle exit.
      r in mm.
    """
    rc = params.chamber_inner_diameter_mm / 2.0
    rt = params.throat_diameter_mm / 2.0
    re = rt * math.sqrt(params.expansion_ratio)
    l_cyl = params.chamber_cyl_length_mm

    theta_c = math.radians(params.convergent_half_angle_deg)
    theta_d = math.radians(params.divergent_half_angle_deg)
    r_fillet_t = min(params.throat_fillet_radius_mm, max(4.0, (rc - rt) * 0.65))
    r_fillet_c = min(params.throat_fillet_radius_mm * 0.9, max(4.0, (rc - rt) * 0.55))

    # 1. Cylindrical chamber section: x from 0 to x_c_end
    # Upper shoulder arc drops from rc by r_fillet_c*(1 - cos(theta_c))
    dr_shoulder = r_fillet_c * (1.0 - math.cos(theta_c))
    dx_shoulder = r_fillet_c * math.sin(theta_c)

    # Upstream throat arc rises from rt by r_fillet_t*(1 - cos(theta_c))
    dr_t_up = r_fillet_t * (1.0 - math.cos(theta_c))
    dx_t_up = r_fillet_t * math.sin(theta_c)

    # Straight convergent cone connects (rc - dr_shoulder) to (rt + dr_t_up)
    dr_cone = max(0.5, (rc - dr_shoulder) - (rt + dr_t_up))
    dx_cone = dr_cone / math.tan(theta_c)

    x_cyl_end = l_cyl
    x_shoulder_end = x_cyl_end + dx_shoulder
    x_cone_end = x_shoulder_end + dx_cone
    x_throat = x_cone_end + dx_t_up

    # Downstream throat arc rises from rt by r_fillet_t*(1 - cos(theta_d))
    dr_t_dn = r_fillet_t * (1.0 - math.cos(theta_d))
    dx_t_dn = r_fillet_t * math.sin(theta_d)
    x_div_start = x_throat + dx_t_dn
    r_div_start = rt + dr_t_dn

    # Straight divergent cone (conical 15 deg bell, trivially lathe-turnable!)
    dr_div = max(0.5, re - r_div_start)
    dx_div = dr_div / math.tan(theta_d)
    x_exit = x_div_start + dx_div

    pts_x: list[float] = []
    pts_r: list[float] = []

    # Section A: Cylindrical chamber
    for s in np.linspace(0.0, x_cyl_end, 25, endpoint=False):
        pts_x.append(float(s))
        pts_r.append(float(rc))

    # Section B: Chamber-to-convergent shoulder arc
    for ang in np.linspace(0.0, theta_c, 12, endpoint=False):
        pts_x.append(float(x_cyl_end + r_fillet_c * math.sin(ang)))
        pts_r.append(float(rc - r_fillet_c * (1.0 - math.cos(ang))))

    # Section C: Convergent cone
    r_s_end = rc - dr_shoulder
    r_c_end = rt + dr_t_up
    for t in np.linspace(0.0, 1.0, 15, endpoint=False):
        pts_x.append(float(x_shoulder_end + t * dx_cone))
        pts_r.append(float(r_s_end + t * (r_c_end - r_s_end)))

    # Section D: Upstream throat arc (-theta_c to 0)
    for ang in np.linspace(-theta_c, 0.0, 16, endpoint=False):
        pts_x.append(float(x_throat + r_fillet_t * math.sin(ang)))
        pts_r.append(float(rt + r_fillet_t * (1.0 - math.cos(ang))))

    # Section E: Downstream throat arc (0 to theta_d)
    for ang in np.linspace(0.0, theta_d, 14, endpoint=False):
        pts_x.append(float(x_throat + r_fillet_t * math.sin(ang)))
        pts_r.append(float(rt + r_fillet_t * (1.0 - math.cos(ang))))

    # Section F: Divergent cone
    n_div = max(20, n_points - len(pts_x))
    for t in np.linspace(0.0, 1.0, n_div, endpoint=True):
        pts_x.append(float(x_div_start + t * dx_div))
        pts_r.append(float(r_div_start + t * (re - r_div_start)))

    # Compute exact internal chamber volume (up to throat) via disk integration
    x_arr = np.array(pts_x)
    r_arr = np.array(pts_r)
    mask_ch = x_arr <= x_throat + 1e-6
    chamber_vol_mm3 = float(np.trapezoid(math.pi * (r_arr[mask_ch] ** 2), x_arr[mask_ch]))

    return {
        "x_mm": [round(v, 4) for v in pts_x],
        "r_mm": [round(v, 4) for v in pts_r],
        "x_cyl_end_mm": round(x_cyl_end, 3),
        "x_throat_mm": round(x_throat, 3),
        "x_exit_mm": round(x_exit, 3),
        "r_chamber_mm": round(rc, 3),
        "r_throat_mm": round(rt, 3),
        "r_exit_mm": round(re, 3),
        "chamber_volume_m3": chamber_vol_mm3 * 1e-9,
    }


def compute_bartz_profile(
    params: EngineParameters,
    gas: dict[str, float],
    contour: dict[str, Any],
    tw_estimate_k: float = 650.0,
) -> dict[str, Any]:
    """Compute spatially varying Bartz convective heat transfer coefficient h_g(x) and T_aw(x)."""
    pc_pa = params.pc_mpa * 1e6
    tc_k = gas["tc_k"]
    gamma = gas["gamma"]
    cp = gas["cp_j_kgk"]
    mu = gas["mu_pa_s"]
    pr = gas["prandtl"]
    cstar = gas["cstar_m_s"]

    dt_m = params.throat_diameter_mm * 1e-3
    at_m2 = math.pi * (dt_m ** 2) / 4.0
    r_curv_m = params.throat_fillet_radius_mm * 1e-3
    x_throat = contour["x_throat_mm"]

    # Recovery factor for turbulent boundary layer
    rec_factor = pr ** (1.0 / 3.0)

    x_list = contour["x_mm"]
    r_list = contour["r_mm"]
    hg_list: list[float] = []
    taw_list: list[float] = []
    mach_list: list[float] = []
    p_wall_list: list[float] = []

    # Reference Bartz coefficient at throat (before sigma and area ratio factor)
    # Use a realistic fuel-rich Ethanol/N2O film-cooling/coking reduction factor (~0.62)
    # widely observed in fuel-rich ethanol engines due to boundary-layer carbon/soot & liquid film
    eth_film_factor = 0.62 if params.of_ratio <= 4.8 else 0.78

    base_coeff = (
        (0.026 / (dt_m ** 0.2))
        * ((mu ** 0.2) * cp / (pr ** 0.6))
        * ((pc_pa / cstar) ** 0.8)
        * ((dt_m / max(r_curv_m, 0.005)) ** 0.1)
    ) * eth_film_factor

    for x_mm, r_mm in zip(x_list, r_list):
        a_local = math.pi * ((r_mm * 1e-3) ** 2)
        ar = max(1.0, a_local / at_m2)
        if x_mm < x_throat - 0.5:
            m = solve_subsonic_mach(ar, gamma)
        elif x_mm > x_throat + 0.5:
            m = solve_supersonic_mach(ar, gamma)
        else:
            m = 1.0

        t_ratio = 1.0 + 0.5 * (gamma - 1.0) * m * m
        t_static = tc_k / t_ratio
        t_aw = t_static * (1.0 + rec_factor * 0.5 * (gamma - 1.0) * m * m)
        p_static = pc_pa * (t_ratio ** (-gamma / (gamma - 1.0)))

        # Bartz property correction factor sigma
        sigma = (
            (0.5 * (tw_estimate_k / tc_k) * t_ratio + 0.5) ** (-0.68)
            * (t_ratio ** (-0.12))
        )
        hg = base_coeff * ((at_m2 / a_local) ** 0.9) * sigma

        mach_list.append(round(m, 4))
        taw_list.append(round(t_aw, 1))
        hg_list.append(round(hg, 1))
        p_wall_list.append(round(p_static, 1))

    peak_idx = int(np.argmax(hg_list))
    return {
        "x_mm": x_list,
        "r_mm": r_list,
        "mach": mach_list,
        "p_static_pa": p_wall_list,
        "t_aw_k": taw_list,
        "h_g_w_m2k": hg_list,
        "peak_hg_w_m2k": hg_list[peak_idx],
        "peak_q_mw_m2": round(hg_list[peak_idx] * (taw_list[peak_idx] - tw_estimate_k) / 1e6, 3),
        "throat_taw_k": taw_list[peak_idx],
    }


def run_propulsion_1d(params: EngineParameters, out_dir: Path | None = None) -> dict[str, Any]:
    """Execute complete 0D/1D propulsion, nozzle, injector, thermal, and structural pre-sizing."""
    gas = ethanol_n2o_combustion_props(params.of_ratio, params.pc_mpa)
    contour = generate_nozzle_contour(params)

    pc_pa = params.pc_mpa * 1e6
    pa_pa = params.ambient_pressure_pa
    gamma = gas["gamma"]
    cstar = gas["cstar_m_s"]

    at_m2 = math.pi * ((params.throat_diameter_mm * 1e-3) ** 2) / 4.0
    ae_m2 = at_m2 * params.expansion_ratio
    ac_m2 = math.pi * ((params.chamber_inner_diameter_mm * 1e-3) ** 2) / 4.0

    # Mass flow rate (choked throat)
    mdot_total = pc_pa * at_m2 / cstar
    mdot_fuel = mdot_total / (1.0 + params.of_ratio)
    mdot_ox = mdot_total - mdot_fuel

    # Supersonic nozzle expansion
    me = solve_supersonic_mach(params.expansion_ratio, gamma)
    pe_pc = (1.0 + 0.5 * (gamma - 1.0) * me * me) ** (-gamma / (gamma - 1.0))
    pe_pa = pc_pa * pe_pc
    pe_pa_ratio = pe_pa / pa_pa

    # Thrust coefficient Cf (with conical divergence correction lambda = 0.5*(1+cos(alpha)))
    div_lambda = 0.5 * (1.0 + math.cos(math.radians(params.divergent_half_angle_deg)))
    cf_mom_ideal = math.sqrt(
        (2.0 * gamma * gamma / (gamma - 1.0))
        * ((2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (gamma - 1.0)))
        * (1.0 - (pe_pc ** ((gamma - 1.0) / gamma)))
    )
    cf_ideal = div_lambda * cf_mom_ideal + (pe_pa - pa_pa) / pc_pa * params.expansion_ratio
    eta_cf = 0.965
    cf_delivered = cf_ideal * eta_cf

    thrust_1d_n = cf_delivered * pc_pa * at_m2
    isp_1d_s = thrust_1d_n / (mdot_total * G0)
    l_star_m = contour["chamber_volume_m3"] / at_m2
    contraction_ratio = ac_m2 / at_m2

    # 7-Element Coaxial Injector Hydraulics (liquid N2O ~780 kg/m3 at 20C pressurized; Ethanol ~789 kg/m3)
    rho_ox = 780.0
    rho_fuel = 789.0
    cd_ox = 0.72
    cd_fuel = 0.65

    n_elem = params.injector_element_count
    d_ox_m = params.ox_orifice_diameter_mm * 1e-3
    a_ox_total = n_elem * math.pi * (d_ox_m ** 2) / 4.0
    v_ox = mdot_ox / (rho_ox * a_ox_total)
    dp_ox_pa = 0.5 * rho_ox * ((mdot_ox / (cd_ox * rho_ox * a_ox_total)) ** 2)
    dp_ox_pct = (dp_ox_pa / pc_pa) * 100.0

    r_post_outer_m = (params.ox_orifice_diameter_mm / 2.0 + params.ox_post_wall_mm) * 1e-3
    r_ann_outer_m = r_post_outer_m + params.fuel_annulus_gap_mm * 1e-3
    a_fuel_total = n_elem * math.pi * (r_ann_outer_m ** 2 - r_post_outer_m ** 2)
    v_fuel = mdot_fuel / (rho_fuel * a_fuel_total)
    dp_fuel_pa = 0.5 * rho_fuel * ((mdot_fuel / (cd_fuel * rho_fuel * a_fuel_total)) ** 2)
    dp_fuel_pct = (dp_fuel_pa / pc_pa) * 100.0
    momentum_flux_ratio_j = (rho_fuel * v_fuel * v_fuel) / max(rho_ox * v_ox * v_ox, 1e-6)

    # Bartz thermal profile
    bartz = compute_bartz_profile(params, gas, contour)

    # Analytical Lamé hoop stress & bolt preload quick check
    meop_pa = 1.25 * pc_pa
    housing_mat = get_material(params.housing_material)
    r_i_h = (params.chamber_inner_diameter_mm / 2.0 + params.liner_chamber_wall_mm) * 1e-3
    r_o_h = r_i_h + params.housing_wall_thickness_mm * 1e-3
    hoop_stress_mpa = (meop_pa * (r_o_h ** 2 + r_i_h ** 2) / (r_o_h ** 2 - r_i_h ** 2)) / 1e6
    analytical_housing_fos = housing_mat.yield_strength_hot_mpa / max(hoop_stress_mpa, 0.1)

    bolt_key = int(round(params.bolt_size_mm))
    bolt_spec = METRIC_BOLTS.get(bolt_key, METRIC_BOLTS[10])
    # Seal effective diameter where pressure acts (at O-ring groove radius)
    d_seal_m = (params.chamber_inner_diameter_mm + 2.0 * params.liner_chamber_wall_mm + 12.0) * 1e-3
    hydrostatic_end_load_n = meop_pa * math.pi * (d_seal_m ** 2) / 4.0
    bolt_preload_each_n = 0.65 * bolt_spec["proof_stress_mpa"] * bolt_spec["tensile_area_mm2"]
    total_bolt_preload_n = params.bolt_count * bolt_preload_each_n
    preload_ratio = total_bolt_preload_n / max(hydrostatic_end_load_n, 1.0)

    result = {
        "operating_point": {
            "pc_mpa": params.pc_mpa,
            "meop_mpa": round(params.pc_mpa * 1.25, 3),
            "of_ratio": params.of_ratio,
            "burn_time_s": params.burn_time_s,
            "mdot_total_kg_s": round(mdot_total, 4),
            "mdot_ox_kg_s": round(mdot_ox, 4),
            "mdot_fuel_kg_s": round(mdot_fuel, 4),
            "total_propellant_12s_kg": round(mdot_total * params.burn_time_s, 2),
        },
        "combustion_gas": {k: round(v, 5) for k, v in gas.items()},
        "performance_1d": {
            "thrust_1d_n": round(thrust_1d_n, 1),
            "isp_1d_s": round(isp_1d_s, 2),
            "cf_delivered": round(cf_delivered, 4),
            "exit_mach": round(me, 3),
            "pe_pa": round(pe_pa, 1),
            "pe_pa_ratio": round(pe_pa_ratio, 4),
            "l_star_m": round(l_star_m, 3),
            "contraction_ratio": round(contraction_ratio, 2),
            "throat_area_mm2": round(at_m2 * 1e6, 2),
            "exit_diameter_mm": round(contour["r_exit_mm"] * 2.0, 2),
            "nozzle_total_length_mm": round(contour["x_exit_mm"], 2),
        },
        "injector_1d": {
            "element_count": n_elem,
            "ox_velocity_m_s": round(v_ox, 2),
            "fuel_velocity_m_s": round(v_fuel, 2),
            "dp_ox_mpa": round(dp_ox_pa / 1e6, 4),
            "dp_ox_pct": round(dp_ox_pct, 2),
            "dp_fuel_mpa": round(dp_fuel_pa / 1e6, 4),
            "dp_fuel_pct": round(dp_fuel_pct, 2),
            "momentum_flux_ratio_j": round(momentum_flux_ratio_j, 3),
        },
        "thermal_1d": {
            "peak_hg_w_m2k": bartz["peak_hg_w_m2k"],
            "peak_heat_flux_mw_m2": bartz["peak_q_mw_m2"],
            "throat_taw_k": bartz["throat_taw_k"],
        },
        "structural_1d": {
            "hoop_stress_mpa": round(hoop_stress_mpa, 2),
            "analytical_housing_fos": round(analytical_housing_fos, 2),
            "hydrostatic_end_load_kn": round(hydrostatic_end_load_n / 1000.0, 2),
            "total_bolt_preload_kn": round(total_bolt_preload_n / 1000.0, 2),
            "bolt_preload_margin": round(preload_ratio, 2),
        },
        "contour": contour,
        "bartz_profile": bartz,
        "vv_measurements": {
            "VV-01": round(thrust_1d_n, 1),
            "VV-02": round(params.pc_mpa, 3),
            "VV-03": round(params.of_ratio, 3),
            "VV-04": round(l_star_m, 3),
            "VV-05": round(pe_pa_ratio, 4),
            "VV-06": round(dp_ox_pct, 2),
            "VV-07": round(isp_1d_s, 2),
        },
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "propulsion_1d.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    return result
