"""FastAPI backend for the RexForge Mission Control Web Console."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from rex_forge.core.decision_tree import build_decision_tree
from rex_forge.core.ledger import EngineeringLedger
from rex_forge.core.vv_contract import VVContractEngine

PROJECT_DIR = Path(os.environ.get("REXFORGE_PROJECT_DIR", "/home/antigravity/rex-forge/projects/rex_5kn"))
WEB_DIST_DIR = Path("/home/antigravity/rex-forge/web/dist")

app = FastAPI(title="RexForge Engineering Control Center API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _ledger() -> EngineeringLedger:
    return EngineeringLedger(PROJECT_DIR)


def _read_json_if_exists(path: Path) -> Optional[dict[str, Any]]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "project_dir": str(PROJECT_DIR)}


@app.get("/api/overview")
def overview(iter_id: Optional[int] = None) -> dict[str, Any]:
    ledger = _ledger()
    spec = ledger.load_requirements()
    iterations = ledger.list_iterations()
    if not iterations:
        return {
            "project_name": spec.project_name,
            "project_description": spec.project_description,
            "iterations": [],
            "latest_iteration_id": None,
        }
    contract = VVContractEngine(ledger)
    target_id = iter_id if iter_id is not None else iterations[-1].id
    matrix = contract.evaluate_matrix(target_id)
    it = ledger.get_iteration(target_id)
    events = [e.model_dump() for e in ledger.list_events(target_id)]
    return {
        "project_name": spec.project_name,
        "project_description": spec.project_description,
        "latest_iteration_id": iterations[-1].id,
        "total_iterations": len(iterations),
        "selected_iteration": it.model_dump(),
        "matrix": matrix,
        "events": events,
    }


@app.get("/api/decision-tree")
def decision_tree() -> dict[str, Any]:
    return build_decision_tree(_ledger())


@app.get("/api/iterations/{iter_id}/detail")
def iteration_detail(iter_id: int) -> dict[str, Any]:
    ledger = _ledger()
    it = ledger.get_iteration(iter_id)
    if it is None:
        raise HTTPException(status_code=404, detail=f"Iteration {iter_id} not found")
    out_dir = ledger.iteration_dir(iter_id)
    contract = VVContractEngine(ledger)
    matrix = contract.evaluate_matrix(iter_id)
    events = [e.model_dump() for e in ledger.list_events(iter_id)]

    cad_manifest = _read_json_if_exists(out_dir / "cad" / "manifest.json")
    prop_1d = _read_json_if_exists(out_dir / "propulsion_1d.json")
    cfd_nozzle = _read_json_if_exists(out_dir / "cfd_nozzle" / "nozzle_cfd_summary.json")
    cfd_injector = _read_json_if_exists(out_dir / "cfd_injector" / "injector_cfd_summary.json")
    fea_summary = _read_json_if_exists(out_dir / "fea" / "fea_summary.json")
    dfm_report = _read_json_if_exists(out_dir / "dfm" / "dfm_report.json")

    images: dict[str, str] = {}
    iter_prefix = f"/runs/iter_{iter_id:03d}"
    img_candidates = {
        "render_isometric": (out_dir / "renders" / "render_isometric.png", f"{iter_prefix}/renders/render_isometric.png"),
        "render_exploded": (out_dir / "renders" / "render_exploded.png", f"{iter_prefix}/renders/render_exploded.png"),
        "render_cutaway": (out_dir / "renders" / "render_cutaway.png", f"{iter_prefix}/renders/render_cutaway.png"),
        "render_injector_closeup": (out_dir / "renders" / "render_injector_closeup.png", f"{iter_prefix}/renders/render_injector_closeup.png"),
        "mach_diamonds": (out_dir / "cfd_nozzle" / "mach_diamonds.png", f"{iter_prefix}/cfd_nozzle/mach_diamonds.png"),
        "injector_streamlines": (out_dir / "cfd_injector" / "injector_streamlines.png", f"{iter_prefix}/cfd_injector/injector_streamlines.png"),
        "fea_stress_cutaway": (out_dir / "fea" / "fea_stress_cutaway.png", f"{iter_prefix}/fea/fea_stress_cutaway.png"),
        "fea_thermal_12s": (out_dir / "fea" / "fea_thermal_12s.png", f"{iter_prefix}/fea/fea_thermal_12s.png"),
    }
    for key, (p, rel_url) in img_candidates.items():
        if p.exists():
            images[key] = rel_url

    return {
        "iteration": it.model_dump(),
        "matrix": matrix,
        "events": events,
        "cad_manifest": cad_manifest,
        "propulsion_1d": prop_1d,
        "cfd_nozzle": cfd_nozzle,
        "cfd_injector": cfd_injector,
        "fea": fea_summary,
        "dfm": dfm_report,
        "images": images,
    }


@app.get("/api/iterations/{iter_id}/cad/{part_name}.glb")
def serve_cad_glb(iter_id: int, part_name: str):
    ledger = _ledger()
    out_dir = ledger.iteration_dir(iter_id)
    safe_name = Path(part_name).name
    glb_path = out_dir / "cad" / "glb" / f"{safe_name}.glb"
    if not glb_path.exists():
        raise HTTPException(status_code=404, detail=f"GLB part not found: {safe_name}")
    return FileResponse(str(glb_path), media_type="model/gltf-binary")


@app.get("/api/iterations/{iter_id}/media/{image_key}.png")
@app.get("/api/iterations/{iter_id}/image/{image_key}")
def serve_iteration_image(iter_id: int, image_key: str):
    ledger = _ledger()
    out_dir = ledger.iteration_dir(iter_id)
    mapping = {
        "render_isometric": out_dir / "renders" / "render_isometric.png",
        "render_exploded": out_dir / "renders" / "render_exploded.png",
        "render_cutaway": out_dir / "renders" / "render_cutaway.png",
        "render_injector_closeup": out_dir / "renders" / "render_injector_closeup.png",
        "mach_diamonds": out_dir / "cfd_nozzle" / "mach_diamonds.png",
        "injector_streamlines": out_dir / "cfd_injector" / "injector_streamlines.png",
        "fea_stress_cutaway": out_dir / "fea" / "fea_stress_cutaway.png",
        "fea_thermal_12s": out_dir / "fea" / "fea_thermal_12s.png",
    }
    p = mapping.get(image_key)
    if p is None or not p.exists():
        raise HTTPException(status_code=404, detail=f"Image not found: {image_key}")
    return FileResponse(str(p), media_type="image/png", headers={"Cache-Control": "no-cache"})


# Mount iteration runs static files & built React SPA
RUNS_DIR = PROJECT_DIR / "runs"
if RUNS_DIR.exists():
    app.mount("/runs", StaticFiles(directory=str(RUNS_DIR)), name="runs")

if WEB_DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIST_DIR), html=True), name="spa")
