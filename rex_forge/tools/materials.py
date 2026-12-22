"""Aerospace engineering material properties database for RexForge."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MaterialProps:
    name: str
    display_name: str
    density_kg_m3: float
    youngs_modulus_pa: float
    poissons_ratio: float
    yield_strength_mpa: float
    yield_strength_hot_mpa: float  # Degraded yield near max operating temp
    thermal_conductivity_w_mk: float
    specific_heat_j_kgk: float
    max_service_temp_k: float
    billet_cost_usd_per_kg: float
    machinability_factor: float    # Relative CNC cycle time multiplier (1.0 = 6061 Al)
    color_hex: str


MATERIALS: dict[str, MaterialProps] = {
    "C11000_Cu": MaterialProps(
        name="C11000_Cu",
        display_name="C11000 ETP Copper",
        density_kg_m3=8940.0,
        youngs_modulus_pa=117e9,
        poissons_ratio=0.34,
        yield_strength_mpa=220.0,
        yield_strength_hot_mpa=110.0,
        thermal_conductivity_w_mk=388.0,
        specific_heat_j_kgk=385.0,
        max_service_temp_k=920.0,
        billet_cost_usd_per_kg=18.5,
        machinability_factor=1.6,
        color_hex="#b87333",
    ),
    "ATJ_Graphite": MaterialProps(
        name="ATJ_Graphite",
        display_name="ATJ Isomolded Graphite",
        density_kg_m3=1760.0,
        youngs_modulus_pa=11.5e9,
        poissons_ratio=0.18,
        yield_strength_mpa=40.0,
        yield_strength_hot_mpa=42.0,
        thermal_conductivity_w_mk=115.0,
        specific_heat_j_kgk=1250.0,
        max_service_temp_k=2400.0,
        billet_cost_usd_per_kg=32.0,
        machinability_factor=0.9,
        color_hex="#33373d",
    ),
    "6061_T6_Al": MaterialProps(
        name="6061_T6_Al",
        display_name="6061-T6 Aluminum",
        density_kg_m3=2700.0,
        youngs_modulus_pa=68.9e9,
        poissons_ratio=0.33,
        yield_strength_mpa=276.0,
        yield_strength_hot_mpa=210.0,
        thermal_conductivity_w_mk=167.0,
        specific_heat_j_kgk=896.0,
        max_service_temp_k=430.0,
        billet_cost_usd_per_kg=8.5,
        machinability_factor=1.0,
        color_hex="#c8d0d8",
    ),
    "304_SS": MaterialProps(
        name="304_SS",
        display_name="304 Stainless Steel",
        density_kg_m3=8000.0,
        youngs_modulus_pa=193e9,
        poissons_ratio=0.29,
        yield_strength_mpa=240.0,
        yield_strength_hot_mpa=195.0,
        thermal_conductivity_w_mk=16.2,
        specific_heat_j_kgk=500.0,
        max_service_temp_k=850.0,
        billet_cost_usd_per_kg=9.5,
        machinability_factor=2.1,
        color_hex="#aeb6bf",
    ),
    "C36000_Brass": MaterialProps(
        name="C36000_Brass",
        display_name="C36000 Free-Machining Brass",
        density_kg_m3=8500.0,
        youngs_modulus_pa=97e9,
        poissons_ratio=0.31,
        yield_strength_mpa=310.0,
        yield_strength_hot_mpa=200.0,
        thermal_conductivity_w_mk=115.0,
        specific_heat_j_kgk=380.0,
        max_service_temp_k=650.0,
        billet_cost_usd_per_kg=14.0,
        machinability_factor=0.8,
        color_hex="#d4a644",
    ),
}

# Standard Metric Socket Head Cap Screws (ISO 4762 Grade 12.9)
METRIC_BOLTS: dict[int, dict[str, float]] = {
    6: {"tensile_area_mm2": 20.1, "head_dia_mm": 10.0, "head_height_mm": 6.0, "proof_stress_mpa": 970.0, "unit_cost_usd": 1.2},
    8: {"tensile_area_mm2": 36.6, "head_dia_mm": 13.0, "head_height_mm": 8.0, "proof_stress_mpa": 970.0, "unit_cost_usd": 1.8},
    10: {"tensile_area_mm2": 58.0, "head_dia_mm": 16.0, "head_height_mm": 10.0, "proof_stress_mpa": 970.0, "unit_cost_usd": 2.6},
    12: {"tensile_area_mm2": 84.3, "head_dia_mm": 18.0, "head_height_mm": 12.0, "proof_stress_mpa": 970.0, "unit_cost_usd": 3.8},
    14: {"tensile_area_mm2": 115.0, "head_dia_mm": 21.0, "head_height_mm": 14.0, "proof_stress_mpa": 970.0, "unit_cost_usd": 5.2},
    16: {"tensile_area_mm2": 157.0, "head_dia_mm": 24.0, "head_height_mm": 16.0, "proof_stress_mpa": 970.0, "unit_cost_usd": 6.8},
}


def get_material(name: str) -> MaterialProps:
    if name not in MATERIALS:
        raise KeyError(f"Unknown material '{name}'. Available: {list(MATERIALS.keys())}")
    return MATERIALS[name]
