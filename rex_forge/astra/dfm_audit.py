"""Forge's Automated Regenerative Cooling Channel & Virtual Architecture Consistency Audit for Astra-25."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rex_forge.astra.cycle_1d import run_astra_cycle_1d
from rex_forge.astra.models import AstraParameters


def run_astra_audit(params: AstraParameters, out_dir: Path) -> dict[str, Any]:
    """Run geometric, cooling channel, and cycle architecture consistency checks (AV-27)."""
    cyc = run_astra_cycle_1d(params)
    rc = cyc["regen_cooling"]
    pb = cyc["expander_power_balance"]
    w_t = rc["throat_channel_width_mm"]
    aspect = params.channel_height_mm / max(w_t, 0.1)

    checks = [
        {"code": "AST-01", "name": "CuCrZr Hot Wall Thickness (>= 0.8 mm)", "passed": params.hot_wall_thickness_mm >= 0.8, "value": f"{params.hot_wall_thickness_mm:.2f} mm"},
        {"code": "AST-02", "name": "Throat Channel Width (>= 0.70 mm)", "passed": w_t >= 0.70, "value": f"{w_t:.2f} mm"},
        {"code": "AST-03", "name": "Throat Channel Aspect Ratio (<= 5.0)", "passed": aspect <= 5.0, "value": f"{aspect:.2f}"},
        {"code": "AST-04", "name": "Throat Rib Width (>= 0.80 mm)", "passed": params.rib_width_throat_mm >= 0.80, "value": f"{params.rib_width_throat_mm:.2f} mm"},
        {"code": "AST-05", "name": "Inconel 718 Jacket Wall (>= 3.0 mm)", "passed": params.jacket_thickness_mm >= 3.0, "value": f"{params.jacket_thickness_mm:.2f} mm"},
        {"code": "AST-06", "name": "Supercritical Margin (P_turb_in > 4.6 MPa CH4 Pc)", "passed": pb["turbine_inlet_pressure_mpa"] > 5.0, "value": f"{pb['turbine_inlet_pressure_mpa']:.2f} MPa"},
        {"code": "AST-07", "name": "Rao 80% Bell Angle Progression (theta_n > theta_e)", "passed": params.rao_theta_n_deg > params.rao_theta_e_deg + 8.0, "value": f"{params.rao_theta_n_deg}° -> {params.rao_theta_e_deg}°"},
    ]
    all_ok = all(c["passed"] for c in checks)
    res = {
        "all_passed": all_ok,
        "passed_count": sum(1 for c in checks if c["passed"]),
        "total_checks": len(checks),
        "checks": checks,
        "vv_measurements": {"AV-27": all_ok},
    }
    d = out_dir / "audit"
    d.mkdir(parents=True, exist_ok=True)
    (d / "audit_report.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res
