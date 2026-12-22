"""End-to-end solver verification tests for CalculiX FEA and OpenFOAM CFD."""

from __future__ import annotations

from pathlib import Path

from rex_forge.core.models import EngineParameters
from rex_forge.tools.fea_calculix import run_fea_calculix


def test_calculix_structural_and_thermal_fea(tmp_path: Path) -> None:
    p = EngineParameters(
        pc_mpa=2.6,
        of_ratio=4.0,
        chamber_inner_diameter_mm=96.0,
        chamber_cyl_length_mm=150.0,
        throat_diameter_mm=43.5,
        expansion_ratio=4.8,
        liner_material="C11000_Cu",
        liner_chamber_wall_mm=12.0,
        housing_material="6061_T6_Al",
        housing_wall_thickness_mm=9.0,
        flange_outer_diameter_mm=204.0,
        flange_thickness_mm=18.0,
        bolt_circle_diameter_mm=172.0,
        bolt_count=12,
        bolt_size_mm=10.0,
        injector_plate_thickness_mm=26.0,
    )
    fea = run_fea_calculix(p, tmp_path)
    assert fea["node_count"] > 100
    assert fea["structural"]["housing_fos"] >= 2.0
    assert fea["structural"]["injector_plate_fos"] >= 2.0
    assert fea["structural"]["bolted_flange_fos"] >= 2.0
    assert fea["thermal_12s"]["peak_throat_temp_k"] > 450.0
    assert Path(fea["structural"]["stress_cutaway_png"]).exists()
    assert Path(fea["thermal_12s"]["thermal_cutaway_png"]).exists()
