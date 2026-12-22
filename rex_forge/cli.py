"""Unified RexForge CLI used by engineers and the 5 autonomous hardware engineering agents."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

from rex_forge.core.decision_tree import build_decision_tree
from rex_forge.core.ledger import EngineeringLedger, GateBlockedError, RoleViolationError
from rex_forge.core.models import AgentRole, EngineParameters, GateStage
from rex_forge.core.vv_contract import VVContractEngine
from rex_forge.tools.cad_builder import build_rex_cad
from rex_forge.tools.cfd_openfoam import run_injector_cfd_openfoam, run_nozzle_cfd_openfoam
from rex_forge.tools.dfm_inspector import run_dfm_and_cost_audit
from rex_forge.tools.fea_calculix import run_fea_calculix
from rex_forge.tools.propulsion_1d import run_propulsion_1d
from rex_forge.tools.renderer import render_cad_views

app = typer.Typer(help="RexForge — Multi-Agent Autonomous Hardware Engineering & V&V CLI")

DEFAULT_PROJECT = Path("/home/antigravity/rex-forge/projects/rex_5kn")


def _get_ledger(project: Path) -> EngineeringLedger:
    return EngineeringLedger(project)


def _resolve_iter(ledger: EngineeringLedger, iter_id: Optional[int]):
    it = ledger.get_iteration(iter_id) if iter_id is not None else ledger.get_latest_iteration()
    if it is None:
        typer.echo("ERROR: No iterations exist. Run `rex-forge init` first.", err=True)
        raise typer.Exit(code=1)
    return it


@app.command()
def init(
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
    baseline: Path = typer.Option(DEFAULT_PROJECT / "baseline_params.json", "--baseline", "-b"),
    summary: str = typer.Option("V1 Baseline naive design seeded for multi-agent autonomous iteration", "--summary"),
):
    """Initialize a project ledger with Iteration 1 from baseline_params.json."""
    ledger = _get_ledger(project)
    if ledger.get_latest_iteration() is not None:
        typer.echo(f"Ledger already initialized at {ledger.db_path} (latest iter={ledger.get_latest_iteration().id}).")
        return
    params = EngineParameters.model_validate_json(baseline.read_text(encoding="utf-8"))
    it = ledger.create_iteration(params=params, summary=summary, gate_stage=GateStage.CONCEPT)
    ledger.log_event(
        it.id,
        AgentRole.SYSTEM,
        "INIT",
        summary,
        {"baseline": str(baseline), "cad_hash": it.cad_hash},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "gate_stage": it.gate_stage.value}, indent=2))


@app.command()
def status(
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    json_out: bool = typer.Option(False, "--json"),
):
    """Show current iteration V&V matrix status, CAD hash, and gate blockers."""
    ledger = _get_ledger(project)
    contract = VVContractEngine(ledger)
    matrix = contract.evaluate_matrix(iter_id)
    if json_out:
        typer.echo(json.dumps(matrix, indent=2))
        return
    typer.echo(
        f"=== REXFORGE STATUS | Iter {matrix['iteration_id']} | Gate: {matrix['gate_stage']} | "
        f"CAD Hash: {matrix['cad_hash']} ==="
    )
    typer.echo(f"V&V Pass: {matrix['counts']['PASS']}/{matrix['total_tests']} ({matrix['pass_pct']}%) | Counts: {matrix['counts']}")
    failing = [t for t in matrix["tests"] if t["status"] != "PASS"]
    if failing:
        typer.echo("\nNon-PASS V&V items:")
        for t in failing:
            typer.echo(
                f"  [{t['status']:7s}] {t['test_id']} ({t['owner_role']:5s}) {t['title']}: "
                f"val={t['measured_value']} {t['units']} | req={t['threshold']}"
            )
    else:
        typer.echo("\nALL 32 V&V TESTS PASSED ON CURRENT CAD HASH!")


@app.command("new-iteration")
def new_iteration(
    params_file: Path = typer.Option(..., "--params-file", "-f"),
    summary: str = typer.Option(..., "--summary", "-s"),
    role: AgentRole = typer.Option(AgentRole.CLARA, "--role", "-r"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Create a new design iteration from an updated parameters JSON file."""
    ledger = _get_ledger(project)
    params = EngineParameters.model_validate_json(params_file.read_text(encoding="utf-8"))
    it = ledger.create_iteration(params=params, summary=summary)
    ledger.log_event(
        it.id,
        role,
        "DESIGN_REVISION",
        summary,
        {"param_diff": it.param_diff, "cad_hash": it.cad_hash},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "param_diff": it.param_diff}, indent=2))


@app.command("run-sizing")
def run_sizing(
    role: AgentRole = typer.Option(AgentRole.ANDIE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Andie: Execute 0D/1D propulsion, nozzle, Bartz thermal, and injector sizing."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    res = run_propulsion_1d(it.params, out_dir)
    ev_path = str(out_dir / "propulsion_1d.json")
    ledger.record_artifact(it.id, it.cad_hash, "propulsion_1d", "propulsion_1d.json", ev_path)

    recorded = {}
    for tid, val in res["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    ledger.log_event(
        it.id,
        role,
        "ANALYSIS_1D",
        f"0D/1D sizing complete: F={res['performance_1d']['thrust_1d_n']} N, Isp={res['performance_1d']['isp_1d_s']} s, Pe/Pa={res['performance_1d']['pe_pa_ratio']}, dP_ox={res['injector_1d']['dp_ox_pct']}%",
        {"performance_1d": res["performance_1d"], "injector_1d": res["injector_1d"], "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "performance_1d": res["performance_1d"], "injector_1d": res["injector_1d"], "thermal_1d": res["thermal_1d"], "structural_1d": res["structural_1d"], "vv": recorded}, indent=2))


@app.command("build-cad")
def build_cad(
    role: AgentRole = typer.Option(AgentRole.DAVE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
    skip_renders: bool = typer.Option(False, "--skip-renders"),
):
    """Dave: Build 7-part parametric build123d CAD assembly, export STEP/GLB, check interference, and render views."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    manifest = build_rex_cad(it.params, out_dir)

    # Lock iteration cad_hash to actual generated B-Rep STEP geometry!
    new_hash = manifest["cad_hash"]
    ledger.update_iteration_cad_hash(it.id, new_hash)
    ev_path = str(out_dir / "cad" / "manifest.json")
    ledger.record_artifact(it.id, new_hash, "cad_manifest", "manifest.json", ev_path)
    ledger.record_artifact(it.id, new_hash, "cad_glb", "assembly.glb", manifest["assembly_glb"])

    renders = {}
    if not skip_renders:
        renders = render_cad_views(out_dir)
        for rname, rpath in renders.items():
            ledger.record_artifact(it.id, new_hash, "cad_render", f"render_{rname}.png", rpath)

    recorded = {}
    for tid, val in manifest["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=new_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    # Re-stamp Andie's 1D checks if sizing was already run on this exact iteration's params
    prop_file = out_dir / "propulsion_1d.json"
    if prop_file.exists():
        prop = json.loads(prop_file.read_text(encoding="utf-8"))
        for tid, val in prop["vv_measurements"].items():
            ledger.record_vv_result(it.id, tid, AgentRole.ANDIE, val, cad_hash=new_hash, evidence_path=str(prop_file))

    ledger.log_event(
        it.id,
        role,
        "CAD_BUILD",
        f"Built 7-part build123d CAD (hash={new_hash}, mass={manifest['total_mass_kg']} kg, interference={manifest['total_interference_mm3']} mm3)",
        {"cad_hash": new_hash, "total_mass_kg": manifest["total_mass_kg"], "renders": renders, "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": new_hash, "total_mass_kg": manifest["total_mass_kg"], "interference_mm3": manifest["total_interference_mm3"], "renders": renders, "vv": recorded}, indent=2))


@app.command("run-cfd")
def run_cfd(
    role: AgentRole = typer.Option(AgentRole.VERA, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Vera: Run OpenFOAM rhoCentralFoam (Mach diamonds + thrust) & simpleFoam (7-element injector streamlines)."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)

    noz = run_nozzle_cfd_openfoam(it.params, out_dir)
    inj = run_injector_cfd_openfoam(it.params, out_dir)

    noz_ev = str(out_dir / "cfd_nozzle" / "nozzle_cfd_summary.json")
    inj_ev = str(out_dir / "cfd_injector" / "injector_cfd_summary.json")
    ledger.record_artifact(it.id, it.cad_hash, "cfd_nozzle", "mach_diamonds.png", noz["mach_diamonds_png"])
    ledger.record_artifact(it.id, it.cad_hash, "cfd_injector", "injector_streamlines.png", inj["streamlines_png"])

    recorded = {}
    for tid, val in noz["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=noz_ev)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}
    for tid, val in inj["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=inj_ev)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    ledger.log_event(
        it.id,
        role,
        "CFD_SIMULATION",
        f"OpenFOAM CFD complete: F_cfd={noz['thrust_cfd_n']} N, Mach diamonds={noz['mach_diamond_count']}, Pe/Pa={noz['pe_pa_cfd']}, dP_inj={inj['dp_pct_pc']}%, maldist={inj['maldistribution_pct']}%",
        {"nozzle": {k: v for k, v in noz.items() if k != "centerline_profile"}, "injector": {k: v for k, v in inj.items() if k != "streamlines_3d"}, "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "vv": recorded}, indent=2))


@app.command("run-fea")
def run_fea(
    role: AgentRole = typer.Option(AgentRole.VERA, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Vera: Run CalculiX 2.21 structural static FEA (1.25x MEOP) & 12s transient Bartz thermal FEA."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)

    fea = run_fea_calculix(it.params, out_dir)
    ev_path = str(out_dir / "fea" / "fea_summary.json")
    ledger.record_artifact(it.id, it.cad_hash, "fea_stress", "fea_stress_cutaway.png", fea["structural"]["stress_cutaway_png"])
    ledger.record_artifact(it.id, it.cad_hash, "fea_thermal", "fea_thermal_12s.png", fea["thermal_12s"]["thermal_cutaway_png"])

    recorded = {}
    for tid, val in fea["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    ledger.log_event(
        it.id,
        role,
        "FEA_SIMULATION",
        f"CalculiX FEA complete: Housing FoS={fea['structural']['housing_fos']}, Inj FoS={fea['structural']['injector_plate_fos']}, Flange FoS={fea['structural']['bolted_flange_fos']}, 12s Throat={fea['thermal_12s']['peak_throat_temp_k']} K",
        {"structural": fea["structural"], "thermal_12s": {k: v for k, v in fea["thermal_12s"].items() if k != "time_history"}, "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "vv": recorded}, indent=2))


@app.command("run-dfm")
def run_dfm(
    role: AgentRole = typer.Option(AgentRole.FORGE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Forge (5th Agent): Run 3-axis CNC DFM rules audit and BOM cost estimation."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)

    dfm = run_dfm_and_cost_audit(it.params, out_dir)
    ev_path = str(out_dir / "dfm" / "dfm_report.json")
    ledger.record_artifact(it.id, it.cad_hash, "dfm_report", "dfm_report.json", ev_path)

    recorded = {}
    for tid, val in dfm["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    failed_codes = [c["code"] + ": " + c["name"] for c in dfm["checks"] if not c["passed"]]
    ledger.log_event(
        it.id,
        role,
        "DFM_AUDIT",
        f"3-Axis CNC DFM {dfm['passed_count']}/{dfm['total_checks']} passed | BOM=${dfm['total_bom_cost_usd']:.2f}",
        {"failed_checks": failed_codes, "total_bom_cost_usd": dfm["total_bom_cost_usd"], "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "passed": dfm["all_dfm_passed"], "failed_checks": failed_codes, "bom_usd": dfm["total_bom_cost_usd"], "vv": recorded}, indent=2))


@app.command("record-visual")
def record_visual(
    passed: bool = typer.Option(..., "--passed/--failed"),
    notes: str = typer.Option(..., "--notes", "-n"),
    role: AgentRole = typer.Option(AgentRole.FORGE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Forge (5th Agent): Record independent visual inspection verdict (VV-32) after viewing renders."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    ev_path = str(out_dir / "renders" / "render_cutaway.png")
    try:
        rec = ledger.record_vv_result(it.id, "VV-32", role, passed, cad_hash=it.cad_hash, evidence_path=ev_path, notes=notes)
    except RoleViolationError as e:
        typer.echo(f"ROLE VIOLATION: {e}", err=True)
        raise typer.Exit(code=2)

    ledger.log_event(
        it.id,
        role,
        "VISUAL_INSPECTION",
        f"Visual inspection {'PASSED' if passed else 'FAILED'}: {notes[:160]}",
        {"passed": passed, "notes": notes, "cad_hash": it.cad_hash},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "test_id": "VV-32", "status": rec.status.value, "notes": notes}, indent=2))


@app.command("log-event")
def log_event(
    role: AgentRole = typer.Option(..., "--role", "-r"),
    event_type: str = typer.Option(..., "--type", "-t"),
    summary: str = typer.Option(..., "--summary", "-s"),
    details_json: str = typer.Option("{}", "--details-json", "-d"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Record a traceable decision or engineering review note into the ledger."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    ev = ledger.log_event(it.id, role, event_type, summary, json.loads(details_json))
    typer.echo(json.dumps(ev.model_dump(), indent=2))


@app.command("advance-gate")
def advance_gate(
    gate: GateStage = typer.Option(..., "--gate", "-g"),
    rationale: str = typer.Option(..., "--rationale", "-m"),
    role: AgentRole = typer.Option(AgentRole.CLARA, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Clara (Chief Engineer): Advance design gate (PDR/CDR/READY_FOR_HOTFIRE) if 0 blockers."""
    ledger = _get_ledger(project)
    contract = VVContractEngine(ledger)
    try:
        res = contract.advance_gate(gate, role, rationale, iter_id)
    except (RoleViolationError, GateBlockedError) as e:
        typer.echo(f"GATE BLOCKED: {e}", err=True)
        raise typer.Exit(code=2)
    typer.echo(json.dumps(res, indent=2))


@app.command("decision-tree")
def decision_tree(project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p")):
    """Export full iteration decision tree as JSON."""
    ledger = _get_ledger(project)
    typer.echo(json.dumps(build_decision_tree(ledger), indent=2))


if __name__ == "__main__":
    app()
