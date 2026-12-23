"""Pydantic parameter & V&V models for Astra-25 (25 kN LOX/LCH4 Closed Expander Cycle Simulation)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AstraParameters(BaseModel):
    """Parametric cycle, regenerative cooling, turbopump, and Rao bell nozzle specification."""

    # Operating Point & Cycle Targets (LOX / LCH4 Closed Expander Cycle)
    pc_mpa: float = Field(5.5, ge=2.5, le=12.0, description="Main chamber stagnation pressure [MPa]")
    of_ratio: float = Field(3.4, ge=2.4, le=4.2, description="LOX / LCH4 oxidizer-to-fuel mass ratio")
    target_thrust_n: float = Field(25000.0, gt=5000.0, description="Target sea-level thrust [N]")
    ambient_pressure_pa: float = Field(101325.0, ge=0.0, description="Ambient pressure [Pa] (101325 = sea-level)")

    # Chamber & Rao 80% Parabolic Bell Nozzle Contour (mm / deg)
    chamber_inner_diameter_mm: float = Field(135.0, ge=60.0, le=300.0)
    chamber_cyl_length_mm: float = Field(260.0, ge=100.0, le=600.0)
    throat_diameter_mm: float = Field(65.0, ge=25.0, le=150.0)
    expansion_ratio: float = Field(10.5, ge=4.0, le=60.0, description="Nozzle exit-to-throat area ratio Ae/At")
    bell_length_fraction: float = Field(0.80, ge=0.65, le=1.0, description="Rao bell length % of 15-deg cone")
    convergent_half_angle_deg: float = Field(35.0, ge=20.0, le=50.0)
    rao_theta_n_deg: float = Field(27.0, ge=18.0, le=36.0, description="Initial parabolic wall angle downstream of throat")
    rao_theta_e_deg: float = Field(9.0, ge=4.0, le=16.0, description="Exit wall angle of Rao bell nozzle")

    # Regenerative Cooling Channels (CuCrZr inner liner + Inconel 718 closeout jacket)
    channel_count: int = Field(72, ge=24, le=180, description="Number of axial milled regenerative cooling channels")
    hot_wall_thickness_mm: float = Field(1.2, ge=0.6, le=3.5, description="CuCrZr hot-gas wall thickness [mm]")
    channel_height_mm: float = Field(3.2, ge=1.0, le=8.0, description="Coolant channel radial height [mm]")
    rib_width_throat_mm: float = Field(1.1, ge=0.5, le=3.5, description="Minimum rib width at throat [mm]")
    jacket_thickness_mm: float = Field(4.5, ge=2.0, le=15.0, description="Inconel 718 structural outer jacket thickness [mm]")
    coolant_inlet_temp_k: float = Field(115.0, ge=100.0, le=140.0, description="Subcooled LCH4 pump discharge temp [K]")

    # Closed Expander Cycle Turbopump & Turbine Parameters
    turbine_pressure_ratio: float = Field(1.65, ge=1.15, le=3.2, description="CH4 drive turbine expansion ratio P_in/P_out")
    turbine_efficiency: float = Field(0.76, ge=0.55, le=0.88)
    fuel_pump_efficiency: float = Field(0.68, ge=0.50, le=0.82)
    ox_pump_efficiency: float = Field(0.70, ge=0.50, le=0.84)
    injector_dp_fraction: float = Field(0.18, ge=0.12, le=0.30, description="Main injector stiffness dP/Pc")
    pump_inlet_pressure_mpa: float = Field(0.35, ge=0.20, le=0.80, description="Tank NPSH inlet pressure [MPa]")

    # Coaxial Injector Architecture (Virtual Geometry)
    injector_element_count: int = Field(37, ge=7, le=91, description="1+6+12+18 concentric rings shear-coaxial elements")
    injector_plate_thickness_mm: float = Field(24.0, ge=12.0, le=50.0)
