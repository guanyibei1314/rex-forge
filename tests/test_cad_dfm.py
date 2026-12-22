"""Integration tests for Dave's build123d CAD builder and Forge's 3-axis CNC DFM & BOM auditor."""

from __future__ import annotations

from pathlib import Path

from rex_forge.core.models import EngineParameters
from rex_forge.tools.cad_builder import build_rex_cad
from rex_forge.tools.dfm_inspector import run_dfm_and_cost_audit


def test_cad_build_zero_interference_and_dfm(tmp_path: Path) -> None:
    p = EngineParameters(
        pc_mpa=2.6,
        of_ratio=4.0,
        chamber_inner_diameter_mm=96.0,
        chamber_cyl_length_mm=150.0,
        throat_diameter_mm=43.5,
        expansion_ratio=4.8,
        liner_material="C11000_Cu",
        liner_chamber_wall_mm=10.0,
        housing_material="6061_T6_Al",
        housing_wall_thickness_mm=9.0,
        flange_outer_diameter_mm=198.0,
        flange_thickness_mm=18.0,
        bolt_circle_diameter_mm=168.0,
        bolt_count=12,
        bolt_size_mm=10.0,
    )
    manifest = build_rex_cad(p, tmp_path)
    assert manifest["all_solids_valid"] is True
    assert manifest["total_interference_mm3"] <= 0.5
    assert len(manifest["parts"]) == 7
    assert Path(manifest["assembly_glb"]).exists()
    for part in manifest["parts"]:
        assert Path(part["step_file"]).exists()
        assert Path(part["glb_file"]).exists()

    dfm = run_dfm_and_cost_audit(p, tmp_path)
    assert dfm["all_dfm_passed"] is True
    assert dfm["total_bom_cost_usd"] > 500.0
