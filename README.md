# RexForge — Open-Source Multi-Agent Autonomous Hardware Engineering & V&V Platform

**RexForge** is an open-source, physics-verified multi-agent hardware engineering framework built from scratch on a 100% open-source engineering stack (`build123d` + `OpenFOAM 1912` + `Gmsh 4.12` + `CalculiX 2.21` + `PyVista` + `FastAPI` + `React/Three.js`), demonstrated end-to-end by autonomously designing and verifying the **Rex 5 kN Pressure-Fed Ethanol / N₂O Liquid Rocket Engine** across 3 full multi-agent iterations (`V1: 17/32 CONCEPT → V2: 30/32 PDR → V3: 32/32 READY_FOR_HOTFIRE`, locked `cad_hash = a0b966a31ae582fb`).

![Rex 5kN Exploded 7-Part B-Rep CAD Assembly](projects/rex_5kn/runs/iter_003/renders/render_exploded.png)

## Key Verification Results (Iteration 3 — `READY_FOR_HOTFIRE` · 32/32 PASS)

| Domain | Solver / Tool | Verified Result | Contract Requirement |
| :--- | :--- | :--- | :--- |
| **Supersonic Thrust & Mach Diamonds** | OpenFOAM 1912 `rhoPimpleFoam` | **`5026.6 N`**, `Me = 2.43`, **2 Mach diamonds**, `4.13%` mass error | `4750–5250 N`, `>= 2` diamonds, `<= 8%` |
| **7-Element Coaxial Injector Flow** | OpenFOAM 1912 `simpleFoam` (68,136 cells) | **`19.01% Pc`** stiffness, **`3.71%`** maldistribution | `14–32% Pc`, `<= 5.0%` maldistribution |
| **MEOP Structural FEA (1.25× Pc)** | Gmsh + CalculiX 2.21 `ccx` | Housing FoS **`14.20`**, Flange **`2.60`**, Injector Plate **`2.10`**, Seal defl **`0.0069 mm`** | `FoS >= 2.0`, deflection `<= 0.08 mm` |
| **12s Heat-Sink Transient Thermal** | CalculiX 2.21 `*HEAT TRANSFER` (Bartz) | Throat **`909.8 K`**, Housing **`393.9 K`**, O-Ring **`426.9 K`** | `<= 920 K` / `<= 430 K` / `<= 460 K` |
| **3D B-Rep CAD & 3-Axis CNC DFM/BOM** | `build123d` (OCCT) + Forge Inspector | **`0.000 mm³`** interference, **`17.09 kg`**, **10/10 DFM**, **`$2,483.88`** BOM | `<= 0.5 mm³`, `<= 24 kg`, `<= $2,500` |

| OpenFOAM Supersonic Mach Diamonds | OpenFOAM 3D 7-Element Injector Streamlines |
| :---: | :---: |
| ![Mach Diamonds](projects/rex_5kn/runs/iter_003/cfd_nozzle/mach_diamonds.png) | ![Injector Streamlines](projects/rex_5kn/runs/iter_003/cfd_injector/injector_streamlines.png) |

| CalculiX 1.25× MEOP Structural FEA | CalculiX 12s Transient Thermal FEA |
| :---: | :---: |
| ![Structural FEA](projects/rex_5kn/runs/iter_003/fea/fea_stress_cutaway.png) | ![Thermal FEA](projects/rex_5kn/runs/iter_003/fea/fea_thermal_12s.png) |

## Direct CAD & Report Downloads

- **Full Formal CAD & Multi-Physics Simulation Report**: [`docs/simulation_report.md`](docs/simulation_report.md)
- **Standalone Interactive 3D CAD & Simulation HTML Viewer** (open directly in any browser): [`docs/rex_5kn_cad_sim_explorer.html`](docs/rex_5kn_cad_sim_explorer.html)
- **All-in-One Iteration 3 CAD + Reports Archive (4.95 MB)**: [`projects/rex_5kn/rex_5kn_iter003_cad_and_reports.zip`](projects/rex_5kn/rex_5kn_iter003_cad_and_reports.zip)
- **Manufacturable 3D STEP Parts (Iteration 3)**: [`projects/rex_5kn/runs/iter_003/cad/step/`](projects/rex_5kn/runs/iter_003/cad/step/)
  - `outer_housing.step` · `chamber_liner.step` · `thrust_mount_flange.step` · `injector_plate.step` · `coaxial_elements.step` · `oxidizer_dome.step` · `fasteners_and_seals.step`
- **3D Assembly GLB**: [`projects/rex_5kn/runs/iter_003/cad/glb/assembly.glb`](projects/rex_5kn/runs/iter_003/cad/glb/assembly.glb)

## 5-Agent Hardware Engineering Architecture

1. **Clara (Chief Engineer)** — Systems architecture, cross-disciplinary trade-offs, revision directives, and strict `CONCEPT → PDR → CDR → READY_FOR_HOTFIRE` gate authority.
2. **Andie (Analysis Engineer)** — 0D/1D Ethanol/N₂O thermochemistry, nozzle contour, Bartz heat transfer, and coaxial injector sizing (`rex_forge/tools/propulsion_1d.py`).
3. **Dave (Design Engineer)** — Parametric 7-part `build123d` B-Rep CAD, STEP/STL/GLB export, and pairwise OpenCASCADE Boolean interference detection (`rex_forge/tools/cad_builder.py`).
4. **Vera (Verification & Simulation Engineer)** — Independent `OpenFOAM 1912` (`rhoPimpleFoam` + `simpleFoam`) & `CalculiX 2.21` (`ccx`) CFD/FEA verification (`cfd_openfoam.py`, `fea_calculix.py`).
5. **Forge (5th Agent: Manufacturing DFM, BOM Cost & Visual Inspector)** — 10-rule 3-axis CNC/lathe DFM audit, itemized prototype BOM cost estimation, and independent visual inspection of rendered CAD views (`dfm_inspector.py`, `renderer.py`).

## Quick Start

```bash
# Install Ubuntu open-source solvers (Ubuntu 24.04)
sudo apt-get install -y openfoam calculix-ccx gmsh xvfb

# Install Python package & run automated test suite (8/8 tests)
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/pytest tests/ -v

# Inspect current Rex 5kN V&V status
.venv/bin/rex-forge status

# Build & launch the interactive FastAPI + React/Three.js Mission Control Web Console
(cd web && npm install && npm run build)
.venv/bin/uvicorn rex_forge.api.server:app --host 0.0.0.0 --port 8000
```
