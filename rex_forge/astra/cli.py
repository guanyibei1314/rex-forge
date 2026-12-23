"""Unified Astra-25 CLI used by engineers and the 5 autonomous virtual simulation agents."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

from rex_forge.astra.cad_builder import build_astra_cad, render_astra_views
from rex_forge.astra.cycle_1d import run_astra_cycle_1d
from rex_forge.astra.dfm_audit import run_astra_audit
from rex_forge.astra.ledger import AstraLedger, GateBlockedError, RoleViolationError, compute_astra_cad_hash
from rex_forge.astra.models import AstraParameters
from rex_forge.astra.sim_calculix import run_astra_fea_calculix
from rex_forge.astra.sim_openfoam import run_astra_nozzle_cfd
from rex_forge.core.decision_tree import build_decision_tree
from rex_forge.core.models import AgentRole, GateStage
from rex_forge.core.vv_contract import VVContractEngine

app = typer.Typer(help="Astra-25 — LOX/LCH4 Closed Expander Cycle Virtual Simulation & V&V CLI")

DEFAULT_PROJECT = Path("/home/antigravity/rex-forge/projects/astra_25kn")


def _get_ledger(project: Path) -> AstraLedger:
    return AstraLedger(project)


def _resolve_iter(ledger: AstraLedger, iter_id: Optional[int]):
    it = ledger.get_iteration(iter_id) if iter_id is not None else ledger.get_latest_iteration()
    if it is None:
        typer.echo("ERROR: No iterations exist. Run `init` first.", err=True)
        raise typer.Exit(code=1)
    return it


@app.command()
def init(
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
    baseline: Path = typer.Option(DEFAULT_PROJECT / "baseline_params.json", "--baseline", "-b"),
    summary: str = typer.Option("V1 Baseline naive Closed Expander Cycle model seeded for multi-agent simulation", "--summary"),
):
    """Initialize Astra-25 ledger with Iteration 1 from baseline_params.json."""
    ledger = _get_ledger(project)
    if ledger.get_latest_iteration() is not None:
        typer.echo(f"Ledger already initialized at {ledger.db_path} (latest iter={ledger.get_latest_iteration().id}).")
        return
    params = AstraParameters.model_validate_json(baseline.read_text(encoding="utf-8"))
    it = ledger.create_iteration(params=params, summary=summary, gate_stage=GateStage.CONCEPT)
    ledger.log_event(
        it.id, AgentRole.SYSTEM, "INIT", summary, {"baseline": str(baseline), "cad_hash": it.cad_hash}
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "gate_stage": it.gate_stage.value}, indent=2))


@app.command()
def status(
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    json_out: bool = typer.Option(False, "--json"),
):
    """Show current iteration V&V matrix status (28 checks), CAD hash, and gate blockers."""
    ledger = _get_ledger(project)
    contract = VVContractEngine(ledger)
    matrix = contract.evaluate_matrix(iter_id)
    if json_out:
        typer.echo(json.dumps(matrix, indent=2))
        return
    typer.echo(
        f"=== ASTRA-25 STATUS | Iter {matrix['iteration_id']} | Gate: {matrix['gate_stage']} | "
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
        typer.echo("\nALL 28 ASTRA-25 V&V TESTS PASSED ON CURRENT CAD HASH!")


@app.command("new-iteration")
def new_iteration(
    params_file: Path = typer.Option(..., "--params-file", "-f"),
    summary: str = typer.Option(..., "--summary", "-s"),
    role: AgentRole = typer.Option(AgentRole.CLARA, "--role", "-r"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Create a new simulation iteration from an updated AstraParameters JSON file."""
    ledger = _get_ledger(project)
    params = AstraParameters.model_validate_json(params_file.read_text(encoding="utf-8"))
    it = ledger.create_iteration(params=params, summary=summary)
    ledger.log_event(
        it.id, role, "DESIGN_REVISION", summary, {"param_diff": it.param_diff, "cad_hash": it.cad_hash}
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "param_diff": it.param_diff}, indent=2))


@app.command("run-cycle")
def run_cycle(
    role: AgentRole = typer.Option(AgentRole.ANDIE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Andie: Execute 0D/1D Methalox Closed Expander Cycle, Rao 80% Bell & Counter-Flow Regen Cooling solver."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    res = run_astra_cycle_1d(it.params, out_dir)
    ev_path = str(out_dir / "cycle_1d.json")
    ledger.record_artifact(it.id, it.cad_hash, "cycle_1d", "cycle_1d.json", ev_path)

    recorded = {}
    for tid, val in res["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    pb = res["expander_power_balance"]
    rc = res["regen_cooling"]
    pf = res["performance_1d"]
    ledger.log_event(
        it.id,
        role,
        "CYCLE_1D",
        f"Closed expander 1D cycle: F={pf['thrust_1d_n']} N, Isp={pf['isp_1d_s']} s, PM={pb['power_balance_margin']}, Twg={rc['peak_hot_wall_temp_k']} K",
        {"performance_1d": pf, "expander_power_balance": pb, "regen_cooling": rc, "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "performance_1d": pf, "expander_power_balance": pb, "regen_cooling": rc, "vv": recorded}, indent=2))


@app.command("build-cad")
def build_cad(
    role: AgentRole = typer.Option(AgentRole.DAVE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Dave: Generate 8-part virtual 3D CAD (STEP/STL/GLB), lock CAD hash, and render 4 studio views."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    manifest = build_astra_cad(it.params, out_dir)
    step_files = [Path(p["step_file"]) for p in manifest["parts"]]
    new_hash = compute_astra_cad_hash(it.params, step_files)
    ledger.update_iteration_cad_hash(it.id, new_hash)
    renders = render_astra_views(out_dir)

    ev_path = str(out_dir / "cad" / "manifest.json")
    ledger.record_artifact(it.id, new_hash, "cad_manifest", "manifest.json", ev_path)
    ledger.record_artifact(it.id, new_hash, "cad_glb", "assembly.glb", manifest["assembly_glb"])
    for rname, rpath in renders.items():
        ledger.record_artifact(it.id, new_hash, "render_png", f"render_{rname}.png", rpath)

    recorded = {}
    for tid, val in manifest["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=new_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    # Re-stamp Andie's 1D cycle results onto the locked STEP CAD hash if cycle_1d.json exists
    cyc_file = out_dir / "cycle_1d.json"
    if cyc_file.exists():
        cyc_data = json.loads(cyc_file.read_text(encoding="utf-8"))
        for tid, val in cyc_data["vv_measurements"].items():
            ledger.record_vv_result(it.id, tid, AgentRole.ANDIE, val, cad_hash=new_hash, evidence_path=str(cyc_file), notes="Synced to locked STEP CAD hash")

    ledger.log_event(
        it.id,
        role,
        "CAD_BUILD",
        f"8-part virtual 3D CAD built & rendered: valid={manifest['all_solids_valid']}, interf={manifest['total_interference_mm3']} mm3, mass={manifest['total_mass_kg']} kg, hash={new_hash}",
        {"cad_hash": new_hash, "renders": renders, "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": new_hash, "all_solids_valid": manifest["all_solids_valid"], "total_interference_mm3": manifest["total_interference_mm3"], "total_mass_kg": manifest["total_mass_kg"], "renders": renders, "vv": recorded}, indent=2))


@app.command("run-cfd")
def run_cfd(
    role: AgentRole = typer.Option(AgentRole.VERA, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Vera: Run OpenFOAM 1912 rhoPimpleFoam supersonic Rao 80% bell nozzle + plume CFD."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    res = run_astra_nozzle_cfd(it.params, out_dir)
    ev_path = str(out_dir / "cfd_nozzle" / "nozzle_cfd_summary.json")
    ledger.record_artifact(it.id, it.cad_hash, "cfd_nozzle", "nozzle_cfd_summary.json", ev_path)
    ledger.record_artifact(it.id, it.cad_hash, "cfd_plot", "mach_diamonds_rao.png", res["mach_diamonds_png"])

    recorded = {}
    for tid, val in res["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    ledger.log_event(
        it.id,
        role,
        "CFD_NOZZLE",
        f"OpenFOAM Rao bell CFD: F={res['thrust_cfd_n']} N, Me={res['exit_mach_cfd']}, mass_err={res['mass_error_pct']}%, diamonds={res['mach_diamond_count']}",
        {"vv": recorded, "png": res["mach_diamonds_png"]},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "mdot_cfd_kg_s": res["mdot_cfd_kg_s"], "thrust_cfd_n": res["thrust_cfd_n"], "mass_error_pct": res["mass_error_pct"], "vv": recorded}, indent=2))


@app.command("run-fea")
def run_fea(
    role: AgentRole = typer.Option(AgentRole.VERA, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Vera: Run Gmsh + CalculiX 2.21 steady-state regenerative thermal & MEOP structural FEA."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    res = run_astra_fea_calculix(it.params, out_dir)
    ev_path = str(out_dir / "fea" / "fea_summary.json")
    thermal_png = res["thermal_steady"]["thermal_png"]
    stress_png = res["structural"]["stress_png"]
    ledger.record_artifact(it.id, it.cad_hash, "fea_summary", "fea_summary.json", ev_path)
    ledger.record_artifact(it.id, it.cad_hash, "fea_plot", "astra_fea_thermal_steady.png", thermal_png)
    ledger.record_artifact(it.id, it.cad_hash, "fea_plot", "astra_fea_stress_meop.png", stress_png)

    recorded = {}
    for tid, val in res["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    ledger.log_event(
        it.id,
        role,
        "FEA_THERMO_STRUCT",
        f"CalculiX steady thermal & MEOP FEA: FoS_jac={res['vv_measurements']['AV-23']}, Twg_peak={res['vv_measurements']['AV-25']} K, Tjac_peak={res['vv_measurements']['AV-26']} K",
        {"vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "vv": recorded, "thermal_png": thermal_png, "stress_png": stress_png}, indent=2))


@app.command("run-audit")
def run_audit(
    role: AgentRole = typer.Option(AgentRole.FORGE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Forge: Run regenerative cooling channel & virtual architecture consistency audit (AV-27)."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    out_dir = ledger.iteration_dir(it.id)
    res = run_astra_audit(it.params, out_dir)
    ev_path = str(out_dir / "astra_audit.json")
    ledger.record_artifact(it.id, it.cad_hash, "dfm_audit", "astra_audit.json", ev_path)

    recorded = {}
    for tid, val in res["vv_measurements"].items():
        rec = ledger.record_vv_result(it.id, tid, role, val, cad_hash=it.cad_hash, evidence_path=ev_path)
        recorded[tid] = {"value": val, "status": rec.status.value, "margin_pct": rec.margin_pct}

    ledger.log_event(
        it.id,
        role,
        "ARCH_AUDIT",
        f"Channel & architecture audit: {res['passed_count']}/{res['total_checks']} passed",
        {"checks": res["checks"], "vv": recorded},
    )
    typer.echo(json.dumps({"iteration_id": it.id, "cad_hash": it.cad_hash, "all_passed": res["all_passed"], "checks": res["checks"], "vv": recorded}, indent=2))


@app.command("record-visual")
def record_visual(
    passed: bool = typer.Option(..., "--passed/--failed"),
    notes: str = typer.Option(..., "--notes", "-n"),
    role: AgentRole = typer.Option(AgentRole.FORGE, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Forge: Record independent visual inspection verdict (AV-28) after inspecting 4 studio renders."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    ev_path = str(ledger.iteration_dir(it.id) / "renders")
    rec = ledger.record_vv_result(it.id, "AV-28", role, passed, cad_hash=it.cad_hash, evidence_path=ev_path, notes=notes)
    ledger.log_event(it.id, role, "VISUAL_INSPECTION", f"AV-28 visual inspection: {rec.status.value} — {notes}", {"passed": passed})
    typer.echo(json.dumps({"test_id": "AV-28", "status": rec.status.value, "cad_hash": it.cad_hash, "notes": notes}, indent=2))


@app.command("log-event")
def log_event(
    role: AgentRole = typer.Option(..., "--role", "-r"),
    event_type: str = typer.Option(..., "--type", "-t"),
    summary: str = typer.Option(..., "--summary", "-s"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Log an engineering review or decision event to the SQLite ledger."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    ev = ledger.log_event(it.id, role, event_type, summary)
    typer.echo(json.dumps({"event_id": ev.id, "iteration_id": it.id, "role": role.value, "event_type": event_type}, indent=2))


@app.command("advance-gate")
def advance_gate(
    target: GateStage = typer.Option(..., "--target", "-t"),
    rationale: str = typer.Option(..., "--rationale", "-m"),
    role: AgentRole = typer.Option(AgentRole.CLARA, "--role", "-r"),
    iter_id: Optional[int] = typer.Option(None, "--iter", "-i"),
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Clara: Advance design maturity gate (CONCEPT -> PDR -> CDR) if and only if all required V&V pass on exact CAD hash."""
    ledger = _get_ledger(project)
    it = _resolve_iter(ledger, iter_id)
    contract = VVContractEngine(ledger)
    try:
        res = contract.advance_gate(target, role, rationale, it.id)
        typer.echo(json.dumps(res, indent=2))
    except (GateBlockedError, RoleViolationError) as exc:
        typer.echo(f"GATE BLOCKED: {exc}", err=True)
        raise typer.Exit(code=2)


@app.command("decision-tree")
def decision_tree(
    project: Path = typer.Option(DEFAULT_PROJECT, "--project", "-p"),
):
    """Export the full Astra-25 multi-agent decision tree & iteration audit log as JSON."""
    ledger = _get_ledger(project)
    typer.echo(json.dumps(build_decision_tree(ledger), indent=2))


if __name__ == "__main__":
    app()
