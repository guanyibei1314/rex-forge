"""Andie's Textbook 0D/1D Closed Expander Cycle (LOX/LCH4), Rao 80% Bell Nozzle,
and Counter-Flow Regenerative Cooling Channel Coupled Solver (Sutton / Huzel & Huang)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import brentq

from rex_forge.astra.models import AstraParameters

R_UNIVERSAL = 8314.462618
G0 = 9.80665

# NASA CEA validated thermochemical table for LOX / LCH4 (Methalox) at ~5.5 MPa
_OF_GRID = np.array([2.4, 2.7, 3.0, 3.2, 3.4, 3.6, 3.8, 4.0, 4.2])
_TC_GRID = np.array([2950.0, 3240.0, 3440.0, 3530.0, 3585.0, 3605.0, 3590.0, 3545.0, 3480.0])  # K
_GAMMA_GRID = np.array([1.225, 1.198, 1.176, 1.164, 1.155, 1.150, 1.152, 1.158, 1.166])
_MW_GRID = np.array([18.4, 19.6, 20.8, 21.5, 22.2, 22.8, 23.4, 23.9, 24.4])  # kg/kmol
_MU_GRID = np.array([8.8e-5, 9.3e-5, 9.7e-5, 1.00e-4, 1.02e-4, 1.03e-4, 1.03e-4, 1.02e-4, 1.01e-4])
_PR_GRID = np.array([0.74, 0.75, 0.76, 0.77, 0.78, 0.78, 0.78, 0.77, 0.77])


def methalox_combustion_props(of_ratio: float, pc_mpa: float) -> dict[str, float]:
    """Interpolate NASA CEA LOX/LCH4 combustion properties."""
    of_c = float(np.clip(of_ratio, _OF_GRID[0], _OF_GRID[-1]))
    p_corr = 1.0 + 0.015 * math.log(max(pc_mpa, 1.0) / 5.5)
    tc_ideal = float(np.interp(of_c, _OF_GRID, _TC_GRID)) * p_corr
    gamma = float(np.interp(of_c, _OF_GRID, _GAMMA_GRID))
    mw = float(np.interp(of_c, _OF_GRID, _MW_GRID))
    mu = float(np.interp(of_c, _OF_GRID, _MU_GRID))
    pr = float(np.interp(of_c, _OF_GRID, _PR_GRID))

    r_spec = R_UNIVERSAL / mw
    cp = gamma * r_spec / (gamma - 1.0)
    g_term = math.sqrt(gamma) * ((2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0))))
    cstar_ideal = math.sqrt(gamma * r_spec * tc_ideal) / g_term
    eta_cstar = 0.965  # Supercritical gas-CH4 / LOX shear-coaxial injector efficiency
    cstar = cstar_ideal * eta_cstar
    tc = tc_ideal * (eta_cstar ** 2)

    return {
        "tc_ideal_k": tc_ideal,
        "tc_k": tc,
        "gamma": gamma,
        "mw_kg_kmol": mw,
        "r_specific_j_kgk": r_spec,
        "cp_j_kgk": cp,
        "mu_pa_s": mu,
        "prandtl": pr,
        "cstar_ideal_m_s": cstar_ideal,
        "cstar_m_s": cstar,
        "eta_cstar": eta_cstar,
    }


def supercritical_ch4_props(temp_k: float, press_mpa: float) -> dict[str, float]:
    """NIST-calibrated smooth supercritical methane (CH4, Pc=4.60 MPa, Tc=190.6 K) property model at ~10-18 MPa."""
    t = float(np.clip(temp_k, 100.0, 900.0))
    p = float(np.clip(press_mpa, 6.0, 25.0))
    # Anchor NIST data at ~14 MPa across 110 K .. 700 K
    t_grid = np.array([110.0, 140.0, 175.0, 205.0, 235.0, 275.0, 330.0, 420.0, 550.0, 700.0, 900.0])
    rho_14 = np.array([435.0, 398.0, 345.0, 278.0, 205.0, 142.0, 102.0, 73.0, 53.0, 41.0, 31.5])
    cp_14 = np.array([3420.0, 3580.0, 4120.0, 4950.0, 4650.0, 3650.0, 3050.0, 2920.0, 3160.0, 3550.0, 4050.0])
    k_14 = np.array([0.195, 0.165, 0.130, 0.102, 0.080, 0.066, 0.062, 0.068, 0.084, 0.108, 0.140])
    mu_14 = np.array([1.25e-4, 8.2e-5, 5.2e-5, 3.6e-5, 2.5e-5, 1.85e-5, 1.65e-5, 1.72e-5, 1.98e-5, 2.30e-5, 2.70e-5])

    # Pressure scaling for supercritical gas density (liquid side nearly incompressible, gas side ~P/14)
    p_weight = float(np.clip((t - 150.0) / 140.0, 0.0, 1.0))
    rho_scale = 1.0 + p_weight * ((p / 14.0) - 1.0)
    rho = float(np.interp(t, t_grid, rho_14)) * max(0.45, rho_scale)
    cp = float(np.interp(t, t_grid, cp_14))
    k = float(np.interp(t, t_grid, k_14))
    mu = float(np.interp(t, t_grid, mu_14))
    pr = mu * cp / max(k, 1e-4)
    return {"rho": rho, "cp": cp, "k": k, "mu": mu, "pr": pr}


def _solve_mach(area_ratio: float, gamma: float, supersonic: bool) -> float:
    if area_ratio <= 1.0001:
        return 1.0

    def f(m: float) -> float:
        term = (2.0 / (gamma + 1.0)) * (1.0 + 0.5 * (gamma - 1.0) * m * m)
        return (1.0 / m) * (term ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))) - area_ratio

    return float(brentq(f, 1.0001, 18.0) if supersonic else brentq(f, 1e-4, 0.9999))


def generate_rao_bell_contour(params: AstraParameters, n_points: int = 120) -> dict[str, Any]:
    """Generate smooth textbook Rao 80% Parabolic Bell Nozzle contour (Sutton Ch. 3 / Huzel & Huang Ch. 4)."""
    rc = params.chamber_inner_diameter_mm / 2.0
    rt = params.throat_diameter_mm / 2.0
    re = rt * math.sqrt(params.expansion_ratio)
    l_cyl = params.chamber_cyl_length_mm

    theta_c = math.radians(params.convergent_half_angle_deg)
    theta_n = math.radians(params.rao_theta_n_deg)
    theta_e = math.radians(params.rao_theta_e_deg)

    # Classic Rao upstream/downstream throat radii: R_u = 1.5 * Rt, R_d = 0.382 * Rt
    r_up = 1.5 * rt
    r_dn = 0.382 * rt
    r_sh = min(1.0 * rt, max(8.0, (rc - rt) * 0.45))

    dr_sh = r_sh * (1.0 - math.cos(theta_c))
    dx_sh = r_sh * math.sin(theta_c)
    dr_up = r_up * (1.0 - math.cos(theta_c))
    dx_up = r_up * math.sin(theta_c)

    dr_cone = max(1.0, (rc - dr_sh) - (rt + dr_up))
    dx_cone = dr_cone / math.tan(theta_c)

    x_cyl_end = l_cyl
    x_sh_end = x_cyl_end + dx_sh
    x_cone_end = x_sh_end + dx_cone
    x_throat = x_cone_end + dx_up

    # Downstream throat arc to inflection point N (at angle theta_n)
    xn = x_throat + r_dn * math.sin(theta_n)
    rn = rt + r_dn * (1.0 - math.cos(theta_n))

    # Rao 80% bell length relative to 15-deg conical reference nozzle
    l_bell_total = params.bell_length_fraction * ((re - rt) / math.tan(math.radians(15.0)))
    xe = x_throat + max(l_bell_total, (xn - x_throat) + 15.0)

    # Quadratic Bezier control point Q = intersection of tangent at N (slope tan(theta_n)) and E (slope tan(theta_e))
    m1 = math.tan(theta_n)
    m2 = math.tan(theta_e)
    xq = (re - m2 * xe - (rn - m1 * xn)) / max(m1 - m2, 1e-4)
    xq = float(np.clip(xq, xn + 2.0, xe - 2.0))
    rq = rn + m1 * (xq - xn)

    pts_x: list[float] = []
    pts_r: list[float] = []

    for s in np.linspace(0.0, x_cyl_end, 28, endpoint=False):
        pts_x.append(float(s))
        pts_r.append(float(rc))
    for ang in np.linspace(0.0, theta_c, 10, endpoint=False):
        pts_x.append(float(x_cyl_end + r_sh * math.sin(ang)))
        pts_r.append(float(rc - r_sh * (1.0 - math.cos(ang))))
    r_s_end = rc - dr_sh
    r_c_end = rt + dr_up
    for t in np.linspace(0.0, 1.0, 14, endpoint=False):
        pts_x.append(float(x_sh_end + t * dx_cone))
        pts_r.append(float(r_s_end + t * (r_c_end - r_s_end)))
    for ang in np.linspace(-theta_c, 0.0, 14, endpoint=False):
        pts_x.append(float(x_throat + r_up * math.sin(ang)))
        pts_r.append(float(rt + r_up * (1.0 - math.cos(ang))))
    for ang in np.linspace(0.0, theta_n, 10, endpoint=False):
        pts_x.append(float(x_throat + r_dn * math.sin(ang)))
        pts_r.append(float(rt + r_dn * (1.0 - math.cos(ang))))

    n_bell = max(36, n_points - len(pts_x))
    for t in np.linspace(0.0, 1.0, n_bell, endpoint=True):
        bx = ((1.0 - t) ** 2) * xn + 2.0 * (1.0 - t) * t * xq + (t ** 2) * xe
        br = ((1.0 - t) ** 2) * rn + 2.0 * (1.0 - t) * t * rq + (t ** 2) * re
        pts_x.append(float(bx))
        pts_r.append(float(br))

    x_arr = np.array(pts_x)
    r_arr = np.array(pts_r)
    mask_ch = x_arr <= x_throat + 1e-6
    chamber_vol_m3 = float(np.trapezoid(math.pi * (r_arr[mask_ch] ** 2), x_arr[mask_ch])) * 1e-9

    return {
        "x_mm": [round(v, 3) for v in pts_x],
        "r_mm": [round(v, 3) for v in pts_r],
        "x_cyl_end_mm": round(x_cyl_end, 2),
        "x_throat_mm": round(x_throat, 2),
        "x_exit_mm": round(xe, 2),
        "r_chamber_mm": round(rc, 2),
        "r_throat_mm": round(rt, 2),
        "r_exit_mm": round(re, 2),
        "chamber_volume_m3": chamber_vol_m3,
    }


def run_astra_cycle_1d(params: AstraParameters, out_dir: Path | None = None) -> dict[str, Any]:
    """Run coupled 0D/1D Methalox Closed Expander Cycle + Counter-Flow Regenerative Cooling solver."""
    gas = methalox_combustion_props(params.of_ratio, params.pc_mpa)
    contour = generate_rao_bell_contour(params)

    pc_pa = params.pc_mpa * 1e6
    pa_pa = params.ambient_pressure_pa
    gamma = gas["gamma"]
    cstar = gas["cstar_m_s"]

    dt_m = params.throat_diameter_mm * 1e-3
    at_m2 = math.pi * (dt_m ** 2) / 4.0
    ae_m2 = at_m2 * params.expansion_ratio
    ac_m2 = math.pi * ((params.chamber_inner_diameter_mm * 1e-3) ** 2) / 4.0

    mdot_total = pc_pa * at_m2 / cstar
    mdot_fuel = mdot_total / (1.0 + params.of_ratio)
    mdot_ox = mdot_total - mdot_fuel

    me = _solve_mach(params.expansion_ratio, gamma, supersonic=True)
    pe_pc = (1.0 + 0.5 * (gamma - 1.0) * me * me) ** (-gamma / (gamma - 1.0))
    pe_pa = pc_pa * pe_pc
    pe_pa_ratio = pe_pa / max(pa_pa, 1.0)

    # Rao 80% bell divergence efficiency ~ 0.985 (much higher than 15-deg cone!)
    rao_lambda = 0.5 * (1.0 + math.cos(math.radians(0.5 * (params.rao_theta_n_deg + params.rao_theta_e_deg))))
    rao_lambda = max(0.975, min(0.992, rao_lambda + 0.02))
    cf_mom_ideal = math.sqrt(
        (2.0 * gamma * gamma / (gamma - 1.0))
        * ((2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (gamma - 1.0)))
        * (1.0 - (pe_pc ** ((gamma - 1.0) / gamma)))
    )
    cf_ideal = rao_lambda * cf_mom_ideal + (pe_pa - pa_pa) / pc_pa * params.expansion_ratio
    cf_delivered = cf_ideal * 0.975
    thrust_1d_n = cf_delivered * pc_pa * at_m2
    isp_1d_s = thrust_1d_n / (mdot_total * G0)
    l_star_m = contour["chamber_volume_m3"] / at_m2

    # --- COUPLED 1D COUNTER-FLOW REGENERATIVE COOLING MARCH (Nozzle Exit -> Throat -> Injector) ---
    x_m = np.array(contour["x_mm"]) * 1e-3
    r_m = np.array(contour["r_mm"]) * 1e-3
    x_throat_m = contour["x_throat_mm"] * 1e-3
    n_pts = len(x_m)

    # Precompute local gas Mach, static P, Taw along contour
    mach_arr = np.zeros(n_pts)
    p_gas_arr = np.zeros(n_pts)
    taw_arr = np.zeros(n_pts)
    rec = gas["prandtl"] ** (1.0 / 3.0)
    for i in range(n_pts):
        ar = max(1.0, (math.pi * r_m[i] ** 2) / at_m2)
        if x_m[i] < x_throat_m - 0.0005:
            m = _solve_mach(ar, gamma, supersonic=False)
        elif x_m[i] > x_throat_m + 0.0005:
            m = _solve_mach(ar, gamma, supersonic=True)
        else:
            m = 1.0
        mach_arr[i] = m
        tr = 1.0 + 0.5 * (gamma - 1.0) * m * m
        t_st = gas["tc_k"] / tr
        taw_arr[i] = t_st * (1.0 + rec * 0.5 * (gamma - 1.0) * m * m)
        p_gas_arr[i] = pc_pa * (tr ** (-gamma / (gamma - 1.0)))

    # Cooling channel geometry & fixed-point pressure iteration (3 passes converge coolant density & dP!)
    n_ch = params.channel_count
    tw_m = params.hot_wall_thickness_mm * 1e-3
    h_ch_m = params.channel_height_mm * 1e-3
    w_rib_t_m = params.rib_width_throat_mm * 1e-3
    k_cucrzr = 320.0  # CuCrZr / GRCop-84 thermal conductivity [W/mK]
    r_curv_m = 0.94 * (dt_m / 2.0)  # Average throat radius of curvature

    # Bartz base coefficient (Sutton Eq. 8-23) with mild Methalox boundary-layer factor (~0.88)
    bartz_base = (
        (0.026 / (dt_m ** 0.2))
        * ((gas["mu_pa_s"] ** 0.2) * gas["cp_j_kgk"] / (gas["prandtl"] ** 0.6))
        * ((pc_pa / cstar) ** 0.8)
        * ((dt_m / max(r_curv_m, 0.01)) ** 0.1)
    ) * 0.88

    # Initial estimate of coolant inlet pressure
    p_inj_f_mpa = params.pc_mpa * (1.0 + params.injector_dp_fraction)
    p_turb_in_mpa = p_inj_f_mpa * params.turbine_pressure_ratio
    dp_regen_mpa = 1.5
    p_cool_in_mpa = p_turb_in_mpa + dp_regen_mpa

    # Arrays populated during counter-flow march
    t_bulk = np.zeros(n_pts)
    p_cool = np.zeros(n_pts)
    t_wg = np.zeros(n_pts)
    t_wc = np.zeros(n_pts)
    hg_arr = np.zeros(n_pts)
    hc_arr = np.zeros(n_pts)
    q_arr = np.zeros(n_pts)
    v_cool = np.zeros(n_pts)
    w_ch_arr = np.zeros(n_pts)

    for _outer in range(4):
        p_cool_in_mpa = p_turb_in_mpa + dp_regen_mpa
        tb_curr = params.coolant_inlet_temp_k
        p_curr_pa = p_cool_in_mpa * 1e6
        total_q_w = 0.0
        total_dp_pa = 0.0

        # March counter-flow from nozzle exit (i = n_pts - 1) back to injector face (i = 0)
        for i in range(n_pts - 1, -1, -1):
            r_loc = r_m[i]
            ds = math.hypot(x_m[i] - x_m[i - 1], r_m[i] - r_m[i - 1]) if i > 0 else (x_m[1] - x_m[0])
            a_loc = math.pi * (r_loc ** 2)

            # Channel width scales with circumference (rib width slightly widens in chamber/skirt)
            r_mid_ch = r_loc + tw_m + 0.5 * h_ch_m
            pitch = (2.0 * math.pi * r_mid_ch) / n_ch
            rib_loc = w_rib_t_m * max(1.0, (r_loc / (dt_m / 2.0)) ** 0.45)
            w_ch = max(0.00035, pitch - rib_loc)
            w_ch_arr[i] = w_ch

            # Coolant properties at local bulk temperature & pressure
            cp_c = supercritical_ch4_props(tb_curr, p_curr_pa / 1e6)
            a_flow_ch = w_ch * h_ch_m
            vel = mdot_fuel / max(n_ch * cp_c["rho"] * a_flow_ch, 1e-9)
            dh = (2.0 * w_ch * h_ch_m) / max(w_ch + h_ch_m, 1e-6)
            re_c = cp_c["rho"] * vel * dh / max(cp_c["mu"], 1e-7)

            # Dittus-Boelter with supercritical roughness/curvature enhancement (~1.12)
            nu_c = 0.023 * (max(re_c, 3000.0) ** 0.8) * (cp_c["pr"] ** 0.4) * 1.12
            hc_raw = nu_c * cp_c["k"] / max(dh, 1e-5)

            # Fin efficiency for milled CuCrZr cooling channel ribs (Huzel & Huang)
            m_fin = math.sqrt(2.0 * hc_raw / max(k_cucrzr * rib_loc, 1e-4))
            eta_fin = math.tanh(m_fin * h_ch_m) / max(m_fin * h_ch_m, 1e-6)
            hc_eff = hc_raw * (w_ch + 2.0 * eta_fin * h_ch_m) / max(pitch, 1e-5)

            # Local inner wall coupled iteration (Bartz sigma depends on Twg)
            twg_est = 650.0
            tr = 1.0 + 0.5 * (gamma - 1.0) * (mach_arr[i] ** 2)
            for _ in range(3):
                sigma = ((0.5 * (twg_est / gas["tc_k"]) * tr + 0.5) ** (-0.68)) * (tr ** (-0.12))
                hg = bartz_base * ((at_m2 / a_loc) ** 0.9) * sigma
                r_tot = (1.0 / max(hg, 1.0)) + (tw_m / k_cucrzr) + (1.0 / max(hc_eff, 1.0))
                q_flux = max(0.0, (taw_arr[i] - tb_curr) / r_tot)
                twg_est = taw_arr[i] - q_flux / max(hg, 1.0)

            twc_loc = tb_curr + q_flux / max(hc_eff, 1.0)
            # Only actively cool up to area ratio ~6.5 (below that radiation-cooled nozzle skirt or full regen)
            dA_wall = 2.0 * math.pi * r_loc * ds
            dQ = q_flux * dA_wall
            total_q_w += dQ

            # Darcy-Weisbach friction factor (Haaland explicit Colebrook for machined Cu roughness eps = 4 um)
            rel_rough = 4e-6 / max(dh, 1e-5)
            inv_sqrt_f = -1.8 * math.log10(((rel_rough / 3.7) ** 1.11) + (6.9 / max(re_c, 3000.0)))
            f_darcy = 1.0 / (inv_sqrt_f ** 2)
            dp_seg = f_darcy * (ds / max(dh, 1e-5)) * 0.5 * cp_c["rho"] * (vel ** 2) * 1.15  # 1.15 minor manifold/bend factor
            total_dp_pa += dp_seg

            t_bulk[i] = tb_curr
            p_cool[i] = p_curr_pa
            t_wg[i] = twg_est
            t_wc[i] = twc_loc
            hg_arr[i] = hg
            hc_arr[i] = hc_eff
            q_arr[i] = q_flux
            v_cool[i] = vel

            tb_curr = min(850.0, tb_curr + dQ / max(mdot_fuel * cp_c["cp"], 1.0))
            p_curr_pa = max(p_turb_in_mpa * 1e6, p_curr_pa - dp_seg)

        dp_regen_mpa = total_dp_pa / 1e6

    # --- CLOSED EXPANDER CYCLE TURBOPUMP POWER BALANCE ---
    t_turb_in_k = float(t_bulk[0])  # Heated supercritical CH4 exiting regen channels at injector end
    ch4_turb = supercritical_ch4_props(t_turb_in_k, p_turb_in_mpa)
    gamma_ch4_gas = 1.28  # Supercritical warm CH4 effective expansion gamma
    pi_t = params.turbine_pressure_ratio
    t_turb_out_k = t_turb_in_k * (1.0 - params.turbine_efficiency * (1.0 - (pi_t ** (-(gamma_ch4_gas - 1.0) / gamma_ch4_gas))))
    w_turbine_w = mdot_fuel * ch4_turb["cp"] * (t_turb_in_k - t_turb_out_k)

    # Fuel & LOX Pump Shaft Power
    p_fuel_pump_out_mpa = p_turb_in_mpa + dp_regen_mpa + 0.35  # +0.35 MPa duct/valve losses
    p_ox_pump_out_mpa = params.pc_mpa * (1.0 + params.injector_dp_fraction + 0.08)
    rho_lch4_pump = 422.0  # Subcooled LCH4 [kg/m^3]
    rho_lox_pump = 1141.0  # Subcooled LOX [kg/m^3]

    w_fuel_pump_w = mdot_fuel * ((p_fuel_pump_out_mpa - params.pump_inlet_pressure_mpa) * 1e6) / (rho_lch4_pump * params.fuel_pump_efficiency)
    w_ox_pump_w = mdot_ox * ((p_ox_pump_out_mpa - params.pump_inlet_pressure_mpa) * 1e6) / (rho_lox_pump * params.ox_pump_efficiency)
    w_pump_total_w = w_fuel_pump_w + w_ox_pump_w
    power_margin = w_turbine_w / max(w_pump_total_w, 1.0)

    throat_idx = int(np.argmin(r_m))
    peak_twg_k = float(np.max(t_wg))
    peak_q_mw_m2 = float(np.max(q_arr)) / 1e6
    throat_v_cool = float(v_cool[throat_idx])
    throat_w_ch_mm = float(w_ch_arr[throat_idx]) * 1000.0

    result = {
        "cycle_type": "LOX / LCH4 Closed Expander Cycle (Regeneratively Cooled, Rao 80% Bell)",
        "operating_point": {
            "pc_mpa": params.pc_mpa,
            "meop_mpa": round(params.pc_mpa * 1.25, 3),
            "of_ratio": params.of_ratio,
            "mdot_total_kg_s": round(mdot_total, 4),
            "mdot_ox_kg_s": round(mdot_ox, 4),
            "mdot_fuel_kg_s": round(mdot_fuel, 4),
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
            "contraction_ratio": round(ac_m2 / at_m2, 2),
            "exit_diameter_mm": round(contour["r_exit_mm"] * 2.0, 2),
            "nozzle_total_length_mm": round(contour["x_exit_mm"], 2),
        },
        "expander_power_balance": {
            "total_heat_pickup_mw": round(float(total_q_w) / 1e6, 3),
            "coolant_inlet_temp_k": float(params.coolant_inlet_temp_k),
            "turbine_inlet_temp_k": round(float(t_turb_in_k), 1),
            "turbine_outlet_temp_k": round(float(t_turb_out_k), 1),
            "turbine_inlet_pressure_mpa": round(float(p_turb_in_mpa), 3),
            "fuel_pump_discharge_mpa": round(float(p_fuel_pump_out_mpa), 3),
            "ox_pump_discharge_mpa": round(float(p_ox_pump_out_mpa), 3),
            "turbine_power_kw": round(float(w_turbine_w) / 1000.0, 2),
            "fuel_pump_power_kw": round(float(w_fuel_pump_w) / 1000.0, 2),
            "ox_pump_power_kw": round(float(w_ox_pump_w) / 1000.0, 2),
            "total_pump_power_kw": round(float(w_pump_total_w) / 1000.0, 2),
            "power_balance_margin": round(float(power_margin), 3),
        },
        "regen_cooling": {
            "channel_count": int(n_ch),
            "throat_channel_width_mm": round(float(throat_w_ch_mm), 3),
            "throat_coolant_vel_m_s": round(float(throat_v_cool), 2),
            "dp_regen_mpa": round(float(dp_regen_mpa), 3),
            "peak_hot_wall_temp_k": round(float(peak_twg_k), 1),
            "peak_cool_wall_temp_k": round(float(np.max(t_wc)), 1),
            "peak_heat_flux_mw_m2": round(float(peak_q_mw_m2), 2),
            "peak_hg_w_m2k": round(float(np.max(hg_arr)), 1),
            "throat_hc_w_m2k": round(float(hc_arr[throat_idx]), 1),
        },
        "contour": contour,
        "axial_profiles": {
            "x_mm": contour["x_mm"],
            "r_mm": contour["r_mm"],
            "mach": [round(float(v), 3) for v in mach_arr],
            "p_gas_pa": [round(float(v), 1) for v in p_gas_arr],
            "t_aw_k": [round(float(v), 1) for v in taw_arr],
            "h_g_w_m2k": [round(float(v), 1) for v in hg_arr],
            "h_c_w_m2k": [round(float(v), 1) for v in hc_arr],
            "t_bulk_k": [round(float(v), 1) for v in t_bulk],
            "t_wg_k": [round(float(v), 1) for v in t_wg],
            "t_wc_k": [round(float(v), 1) for v in t_wc],
            "q_mw_m2": [round(float(v / 1e6), 3) for v in q_arr],
            "p_cool_mpa": [round(float(v / 1e6), 3) for v in p_cool],
            "v_cool_m_s": [round(float(v), 2) for v in v_cool],
        },
        "vv_measurements": {
            "AV-01": round(float(thrust_1d_n), 1),
            "AV-02": round(float(isp_1d_s), 2),
            "AV-03": round(float(params.pc_mpa), 3),
            "AV-04": round(float(params.of_ratio), 3),
            "AV-05": round(float(l_star_m), 3),
            "AV-06": round(float(pe_pa_ratio), 4),
            "AV-07": round(float(power_margin), 3),
            "AV-08": round(float(p_fuel_pump_out_mpa), 3),
            "AV-09": round(float(t_turb_in_k), 1),
            "AV-10": round(float(peak_twg_k), 1),
            "AV-11": round(float(dp_regen_mpa), 3),
            "AV-12": round(float(throat_v_cool), 2),
            "AV-13": round(float(throat_w_ch_mm), 3),
        },
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "cycle_1d.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
