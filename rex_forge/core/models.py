"""Pydantic domain models for RexForge hardware engineering & V&V contracts."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class AgentRole(str, Enum):
    CLARA = "clara"    # Chief Engineer: requirements, macro decisions, PDR->CDR gatekeeper
    ANDIE = "andie"    # Analysis Engineer: 0D/1D propulsion, thermal, stress sizing
    DAVE = "dave"      # Design Engineer: parametric build123d 3D CAD
    VERA = "vera"      # Verification & Simulation Engineer: OpenFOAM CFD & CalculiX FEA
    FORGE = "forge"    # 5th Agent: 3-axis CNC DFM, BOM cost & visual inspection
    SYSTEM = "system"  # Automated harness / initialization


class GateStage(str, Enum):
    CONCEPT = "CONCEPT"
    PDR = "PDR"
    CDR = "CDR"
    READY_FOR_HOTFIRE = "READY_FOR_HOTFIRE"


class VVStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    STALE = "STALE"
    NOT_RUN = "NOT_RUN"
    ERROR = "ERROR"


class TestDomain(str, Enum):
    PROPULSION_1D = "PROPULSION_1D"
    CAD_GEOMETRY = "CAD_GEOMETRY"
    CFD_NOZZLE = "CFD_NOZZLE"
    CFD_INJECTOR = "CFD_INJECTOR"
    FEA_STRUCTURAL = "FEA_STRUCTURAL"
    FEA_THERMAL = "FEA_THERMAL"
    DFM_COST = "DFM_COST"
    VISUAL_INSPECTION = "VISUAL_INSPECTION"


# Strict Do-er vs Check-er enforcement: who is legally allowed to record verdicts per domain
DOMAIN_ALLOWED_ROLES: dict[TestDomain, set[AgentRole]] = {
    TestDomain.PROPULSION_1D: {AgentRole.ANDIE, AgentRole.VERA},
    TestDomain.CAD_GEOMETRY: {AgentRole.DAVE, AgentRole.FORGE},
    TestDomain.CFD_NOZZLE: {AgentRole.VERA},
    TestDomain.CFD_INJECTOR: {AgentRole.VERA},
    TestDomain.FEA_STRUCTURAL: {AgentRole.VERA},
    TestDomain.FEA_THERMAL: {AgentRole.VERA},
    TestDomain.DFM_COST: {AgentRole.FORGE},
    TestDomain.VISUAL_INSPECTION: {AgentRole.FORGE},
}


class EngineParameters(BaseModel):
    """Parametric hardware definition for the Rex 5 kN Ethanol/N2O liquid rocket engine."""

    # Operating Point
    pc_mpa: float = Field(2.5, gt=0.5, le=10.0, description="Chamber stagnation pressure [MPa]")
    of_ratio: float = Field(4.2, gt=1.5, le=9.0, description="Oxidizer (N2O) to Fuel (Ethanol) mass ratio")
    target_thrust_n: float = Field(5000.0, gt=500.0, description="Target sea-level thrust [N]")
    burn_time_s: float = Field(12.0, gt=1.0, le=60.0, description="Nominal burn duration [s]")
    ambient_pressure_pa: float = Field(101325.0, gt=0.0, description="Ambient pressure [Pa]")

    # Chamber & Nozzle Inner Contour
    chamber_inner_diameter_mm: float = Field(94.0, gt=30.0, le=250.0)
    chamber_cyl_length_mm: float = Field(145.0, gt=40.0, le=450.0)
    throat_diameter_mm: float = Field(43.0, gt=15.0, le=120.0)
    expansion_ratio: float = Field(4.6, gt=1.5, le=15.0, description="Nozzle exit-to-throat area ratio Ae/At")
    convergent_half_angle_deg: float = Field(35.0, ge=15.0, le=60.0)
    divergent_half_angle_deg: float = Field(15.0, ge=8.0, le=25.0)
    throat_fillet_radius_mm: float = Field(16.0, ge=4.0, le=60.0)

    # Heat-Sink Liner & Structural Outer Housing
    liner_material: str = Field("C11000_Cu", description="C11000_Cu | ATJ_Graphite | 304_SS")
    liner_chamber_wall_mm: float = Field(9.0, ge=2.0, le=35.0, description="Radial thickness of liner in cylindrical section [mm]")
    housing_material: str = Field("6061_T6_Al", description="6061_T6_Al | 304_SS")
    housing_wall_thickness_mm: float = Field(8.5, ge=2.0, le=35.0, description="Structural outer shell wall thickness [mm]")

    # Bolted Main Flange & Thrust Mount Plate
    flange_outer_diameter_mm: float = Field(192.0, ge=120.0, le=360.0)
    flange_thickness_mm: float = Field(18.0, ge=6.0, le=50.0)
    bolt_circle_diameter_mm: float = Field(162.0, ge=100.0, le=320.0)
    bolt_count: int = Field(12, ge=4, le=24)
    bolt_size_mm: float = Field(10.0, ge=6.0, le=16.0, description="Metric SHCS nominal diameter (M6/M8/M10/M12)")
    mount_flange_thickness_mm: float = Field(12.0, ge=5.0, le=30.0)
    mount_ear_span_mm: float = Field(244.0, ge=150.0, le=420.0)

    # 7-Element Coaxial Injector & Oxidizer Dome
    injector_plate_thickness_mm: float = Field(26.0, ge=8.0, le=60.0)
    injector_element_count: int = Field(7, ge=1, le=19, description="1 center + (N-1) outer ring")
    injector_ring_radius_mm: float = Field(26.0, ge=10.0, le=80.0)
    ox_orifice_diameter_mm: float = Field(3.6, ge=1.0, le=12.0, description="Inner N2O post bore diameter [mm]")
    ox_post_wall_mm: float = Field(1.0, ge=0.5, le=4.0, description="Coaxial post wall thickness [mm]")
    fuel_annulus_gap_mm: float = Field(0.55, ge=0.2, le=3.0, description="Radial ethanol annulus gap [mm]")
    ox_post_length_mm: float = Field(38.0, ge=12.0, le=80.0)
    dome_wall_thickness_mm: float = Field(14.0, ge=4.0, le=40.0)
    dome_inlet_diameter_mm: float = Field(16.0, ge=6.0, le=40.0)
    oring_groove_depth_mm: float = Field(2.6, ge=1.5, le=6.0)
    oring_groove_width_mm: float = Field(4.8, ge=2.5, le=10.0)


class TopLevelRequirement(BaseModel):
    id: str
    title: str
    description: str
    priority: str = "MUST"


class VVTestDefinition(BaseModel):
    id: str
    parent_req_id: str
    title: str
    domain: TestDomain
    owner_role: AgentRole
    required_for_gate: GateStage = GateStage.CDR
    units: str = ""
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    expected_bool: Optional[bool] = None
    description: str = ""

    def format_threshold(self) -> str:
        if self.expected_bool is not None:
            return "true" if self.expected_bool else "false"
        parts = []
        if self.min_value is not None:
            parts.append(f">= {self.min_value:g}")
        if self.max_value is not None:
            parts.append(f"<= {self.max_value:g}")
        u = f" {self.units}" if self.units else ""
        return (" and ".join(parts) + u) if parts else "manual"

    def evaluate(self, value: float | bool) -> tuple[VVStatus, Optional[float]]:
        """Evaluate measured value against requirement bounds, returning (status, margin_pct)."""
        if self.expected_bool is not None:
            passed = bool(value) is self.expected_bool
            return (VVStatus.PASS if passed else VVStatus.FAIL), (100.0 if passed else -100.0)

        val = float(value)
        margins: list[float] = []
        passed = True
        if self.min_value is not None:
            if val < self.min_value:
                passed = False
            denom = abs(self.min_value) if abs(self.min_value) > 1e-9 else 1.0
            margins.append(((val - self.min_value) / denom) * 100.0)
        if self.max_value is not None:
            if val > self.max_value:
                passed = False
            denom = abs(self.max_value) if abs(self.max_value) > 1e-9 else 1.0
            margins.append(((self.max_value - val) / denom) * 100.0)

        margin_pct = round(min(margins), 2) if margins else None
        return (VVStatus.PASS if passed else VVStatus.FAIL), margin_pct


class RequirementsSpec(BaseModel):
    project_name: str
    project_description: str
    top_level_requirements: list[TopLevelRequirement]
    vv_tests: list[VVTestDefinition]


class VVResultRecord(BaseModel):
    id: Optional[int] = None
    iteration_id: int
    cad_hash: str
    test_id: str
    agent_role: AgentRole
    status: VVStatus
    measured_value: Optional[float] = None
    units: str = ""
    threshold_text: str = ""
    margin_pct: Optional[float] = None
    evidence_path: str = ""
    notes: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AgentEventRecord(BaseModel):
    id: Optional[int] = None
    iteration_id: int
    agent_role: AgentRole
    event_type: str
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class IterationRecord(BaseModel):
    id: int
    parent_iteration_id: Optional[int] = None
    gate_stage: GateStage = GateStage.CONCEPT
    cad_hash: str = ""
    params: EngineParameters
    param_diff: dict[str, dict[str, Any]] = Field(default_factory=dict)
    summary: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
