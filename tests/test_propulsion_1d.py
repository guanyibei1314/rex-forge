"""Physics validation tests for Andie's 0D/1D Ethanol/N2O propulsion and Bartz heat transfer engine."""

from __future__ import annotations

from rex_forge.core.models import EngineParameters
from rex_forge.tools.propulsion_1d import run_propulsion_1d


def test_propulsion_1d_scaling_and_physics() -> None:
    p = EngineParameters(
        pc_mpa=2.6,
        of_ratio=4.0,
        chamber_inner_diameter_mm=96.0,
        chamber_cyl_length_mm=200.0,
        throat_diameter_mm=43.5,
        expansion_ratio=4.6,
        ox_orifice_diameter_mm=3.2,
    )
    res = run_propulsion_1d(p)
    perf = res["performance_1d"]
    assert 4500.0 <= perf["thrust_1d_n"] <= 5600.0
    assert 200.0 <= perf["isp_1d_s"] <= 260.0
    assert 2.2 <= perf["exit_mach"] <= 3.2
    assert 0.50 <= perf["pe_pa_ratio"] <= 0.90
    assert 1.0 <= perf["l_star_m"] <= 1.7
    assert res["thermal_1d"]["peak_hg_w_m2k"] > 1000.0
    assert len(res["contour"]["x_mm"]) >= 80


def test_higher_pc_increases_thrust() -> None:
    p_low = EngineParameters(pc_mpa=2.0, throat_diameter_mm=42.0, expansion_ratio=4.5)
    p_high = EngineParameters(pc_mpa=3.0, throat_diameter_mm=42.0, expansion_ratio=4.5)
    r_low = run_propulsion_1d(p_low)
    r_high = run_propulsion_1d(p_high)
    assert r_high["performance_1d"]["thrust_1d_n"] > r_low["performance_1d"]["thrust_1d_n"] * 1.4
