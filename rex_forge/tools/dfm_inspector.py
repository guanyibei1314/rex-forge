"""Forge's 3-Axis CNC / Lathe DFM Rule Auditor and Parametric BOM/Cost Estimator."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from rex_forge.core.models import EngineParameters
from rex_forge.tools.materials import METRIC_BOLTS, get_material


def run_dfm_and_cost_audit(params: EngineParameters, out_dir: Path) -> dict[str, Any]:
    """Audit 3-axis CNC / lathe manufacturability rules and estimate full prototype BOM cost."""
    manifest_path = out_dir / "cad" / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"CAD manifest missing at {manifest_path}; run build-cad first.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    rc = params.chamber_inner_diameter_mm / 2.0
    r_liner_od = rc + params.liner_chamber_wall_mm
    r_housing_od = r_liner_od + 0.15 + params.housing_wall_thickness_mm
    r_flange = params.flange_outer_diameter_mm / 2.0
    r_bcd = params.bolt_circle_diameter_mm / 2.0
    bolt_key = int(round(params.bolt_size_mm))
    bolt_spec = METRIC_BOLTS.get(bolt_key)

    checks: list[dict[str, Any]] = []

    def add_check(code: str, name: str, passed: bool, value: str, requirement: str, recommendation: str = "") -> None:
        checks.append(
            {
                "code": code,
                "name": name,
                "passed": passed,
                "value": value,
                "requirement": requirement,
                "recommendation": recommendation if not passed else "",
            }
        )

    # 1. Minimum machinable wall thickness (>= 2.5 mm for structural walls, >= 0.8 mm for lathe brass posts)
    min_struct_wall = min(
        params.liner_chamber_wall_mm,
        params.housing_wall_thickness_mm,
        params.dome_wall_thickness_mm,
        params.flange_thickness_mm,
    )
    add_check(
        "DFM-01",
        "Minimum Structural Wall Thickness (3-Axis CNC/Lathe)",
        min_struct_wall >= 4.0,
        f"{min_struct_wall:.2f} mm",
        ">= 4.0 mm to prevent chatter & distortion during turning",
        "Increase liner_chamber_wall_mm, housing_wall_thickness_mm, or dome_wall_thickness_mm >= 4.0 mm.",
    )

    # 2. Standard Metric Fastener Size (M6/M8/M10/M12/M14/M16)
    add_check(
        "DFM-02",
        "Standard COTS Metric Socket-Head Bolt Size",
        bolt_spec is not None and abs(params.bolt_size_mm - bolt_key) < 0.01,
        f"M{params.bolt_size_mm:g}",
        "Must be standard ISO 4762 M6/M8/M10/M12/M14/M16",
        "Set bolt_size_mm to 8, 10, or 12.",
    )
    head_dia = bolt_spec["head_dia_mm"] if bolt_spec else params.bolt_size_mm * 1.6
    socket_od = head_dia + 4.0  # Hex socket wrench outer clearance

    # 3. Bolt Head Radial Clearance to Housing OD (wrench access!)
    bolt_inner_radial_gap = (r_bcd - socket_od / 2.0) - (r_housing_od + 2.0)
    add_check(
        "DFM-03",
        "Bolt Socket Wrench Clearance to Housing OD",
        bolt_inner_radial_gap >= 2.0,
        f"{bolt_inner_radial_gap:.2f} mm",
        ">= 2.0 mm clearance between wrench OD and chamber barrel",
        "Increase bolt_circle_diameter_mm (and flange_outer_diameter_mm) for socket wrench access.",
    )

    # 4. Bolt Edge Distance to Flange Outer Diameter (>= 1.25 * bolt_dia)
    edge_dist = r_flange - r_bcd
    min_edge = 1.25 * params.bolt_size_mm
    add_check(
        "DFM-04",
        "Flange Bolt Edge Distance",
        edge_dist >= min_edge,
        f"{edge_dist:.2f} mm (min {min_edge:.1f} mm)",
        ">= 1.25 x bolt diameter",
        "Increase flange_outer_diameter_mm relative to bolt_circle_diameter_mm.",
    )

    # 5. Bolt-to-Bolt Circumferential Pitch (>= 2.5 * bolt_dia for wrenching)
    bolt_pitch = (math.pi * params.bolt_circle_diameter_mm) / max(params.bolt_count, 1)
    min_pitch = 2.5 * params.bolt_size_mm
    add_check(
        "DFM-05",
        "Bolt Circumferential Pitch Clearance",
        bolt_pitch >= min_pitch,
        f"{bolt_pitch:.1f} mm (min {min_pitch:.1f} mm)",
        ">= 2.5 x bolt diameter",
        "Reduce bolt_count or increase bolt_circle_diameter_mm.",
    )

    # 6. Coaxial Oxidizer Post Drill Aspect Ratio (L/D <= 12 for standard parabolic flute drill on lathe)
    ox_ld = params.ox_post_length_mm / max(params.ox_orifice_diameter_mm, 0.5)
    add_check(
        "DFM-06",
        "Coaxial Post Gun-Drill / Deep-Hole L/D Ratio",
        ox_ld <= 12.0 and params.ox_orifice_diameter_mm >= 2.2,
        f"L/D = {ox_ld:.1f}, ID = {params.ox_orifice_diameter_mm:.2f} mm",
        "L/D <= 12.0 and ID >= 2.2 mm for standard lathe drilling without gun-drill",
        "Increase ox_orifice_diameter_mm or shorten ox_post_length_mm.",
    )

    # 7. Coaxial Post Wall & Annulus Gap Machinability
    add_check(
        "DFM-07",
        "Coaxial Post Wall & Fuel Annulus Tolerance",
        params.ox_post_wall_mm >= 0.8 and params.fuel_annulus_gap_mm >= 0.35,
        f"wall={params.ox_post_wall_mm:.2f} mm, gap={params.fuel_annulus_gap_mm:.2f} mm",
        "post wall >= 0.8 mm, annulus gap >= 0.35 mm for standard +/-0.05 mm CNC",
        "Keep ox_post_wall_mm >= 0.8 mm and fuel_annulus_gap_mm >= 0.35 mm.",
    )

    # 8. Injector Plate Hole Ligament & Boring Accessibility
    geom = manifest.get("geometry_checks", {})
    min_lig = min(
        geom.get("center_to_outer_ligament_mm", 0.0),
        geom.get("ring_ligament_mm", 0.0),
        geom.get("chamber_edge_ligament_mm", 0.0),
    )
    add_check(
        "DFM-08",
        "Injector Bore Ligament Thickness",
        min_lig >= 3.0,
        f"{min_lig:.2f} mm",
        ">= 3.0 mm solid web between injector ports & chamber wall",
        "Adjust injector_ring_radius_mm or orifice diameter to maintain >= 3.0 mm ligaments.",
    )

    # 9. Nozzle Conical Geometry 3-Axis Lathe Turnability (no undercuts, divergent angle >= 10 deg)
    lathe_ok = 20.0 <= params.convergent_half_angle_deg <= 50.0 and 10.0 <= params.divergent_half_angle_deg <= 20.0
    add_check(
        "DFM-09",
        "Nozzle Internal Boring Bar Access (Zero Undercuts)",
        lathe_ok,
        f"conv={params.convergent_half_angle_deg}°, div={params.divergent_half_angle_deg}°",
        "Standard boring bar angles (conv 20-50°, div 10-20°), 100% 3-axis/lathe turnable",
        "Keep convergent angle 20-50° and divergent angle 10-20°.",
    )

    # 10. Zero CAD Interference
    inter_vol = manifest.get("total_interference_mm3", 0.0)
    add_check(
        "DFM-10",
        "Assembly Fit & Zero Solid Interference",
        inter_vol <= 0.5,
        f"{inter_vol:.3f} mm^3",
        "<= 0.5 mm^3",
        "Resolve overlapping solid dimensions in CAD.",
    )

    all_dfm_passed = all(c["passed"] for c in checks)

    # Parametric BOM & 3-Axis CNC Shop Cost Estimation (realistic US prototype shop rates)
    shop_rate_usd_hr = 85.0
    bom_items: list[dict[str, Any]] = []
    total_cost_usd = 0.0

    # Estimated machining hours per part (3-axis lathe + vertical mill)
    base_hours = {
        "outer_housing": 4.2,
        "chamber_liner": 3.0,
        "thrust_mount_flange": 1.6,
        "injector_plate": 3.4,
        "coaxial_elements": 2.2,
        "oxidizer_dome": 2.8,
        "fasteners_and_seals": 0.0,
    }

    for part in manifest["parts"]:
        name = part["name"]
        if name == "fasteners_and_seals":
            unit_b = bolt_spec["unit_cost_usd"] if bolt_spec else 3.0
            fastener_cost = params.bolt_count * (unit_b + 0.8) + 38.0  # SHCS + nuts + copper gaskets/Viton O-rings
            bom_items.append(
                {
                    "part": part["display_name"],
                    "material": "ISO 4762 Gr 12.9 + Cu/Viton",
                    "finished_mass_kg": part["mass_kg"],
                    "billet_mass_kg": 0.0,
                    "material_cost_usd": round(fastener_cost, 2),
                    "machining_hours": 0.0,
                    "machining_cost_usd": 0.0,
                    "subtotal_usd": round(fastener_cost, 2),
                }
            )
            total_cost_usd += fastener_cost
            continue

        mat = get_material(part["material"])
        # Raw cylindrical/plate billet bounding volume (buy-to-fly ratio ~2.4x for turned parts)
        bbox = part["bbox_mm"]
        dx = max(10.0, bbox[1][0] - bbox[0][0]) + 10.0
        dy = max(10.0, bbox[1][1] - bbox[0][1]) + 8.0
        dz = max(10.0, bbox[1][2] - bbox[0][2]) + 8.0
        if name == "thrust_mount_flange":
            stock_vol_m3 = (dx * dy * dz) * 1e-9
        else:
            r_stock = max(dy, dz) / 2.0
            stock_vol_m3 = math.pi * (r_stock ** 2) * dx * 1e-9

        billet_mass_kg = max(part["mass_kg"] * 1.4, stock_vol_m3 * mat.density_kg_m3)
        mat_cost = billet_mass_kg * mat.billet_cost_usd_per_kg
        hrs = base_hours.get(name, 2.0) * mat.machinability_factor
        mach_cost = hrs * shop_rate_usd_hr
        sub = mat_cost + mach_cost
        total_cost_usd += sub

        bom_items.append(
            {
                "part": part["display_name"],
                "material": mat.display_name,
                "finished_mass_kg": part["mass_kg"],
                "billet_mass_kg": round(billet_mass_kg, 2),
                "material_cost_usd": round(mat_cost, 2),
                "machining_hours": round(hrs, 2),
                "machining_cost_usd": round(mach_cost, 2),
                "subtotal_usd": round(sub, 2),
            }
        )

    result = {
        "all_dfm_passed": all_dfm_passed,
        "passed_count": sum(1 for c in checks if c["passed"]),
        "total_checks": len(checks),
        "checks": checks,
        "bom": bom_items,
        "total_bom_cost_usd": round(total_cost_usd, 2),
        "vv_measurements": {
            "VV-30": all_dfm_passed,
            "VV-31": round(total_cost_usd, 2),
        },
    }

    dfm_dir = out_dir / "dfm"
    dfm_dir.mkdir(parents=True, exist_ok=True)
    (dfm_dir / "dfm_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
