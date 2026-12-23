"""Automated test suite for Astra-25 (25 kN LOX/LCH4 Closed Expander Cycle virtual simulation)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from rex_forge.astra.cad_builder import build_astra_cad
from rex_forge.astra.cycle_1d import run_astra_cycle_1d
from rex_forge.astra.dfm_audit import run_astra_audit
from rex_forge.astra.ledger import AstraLedger, GateBlockedError, RoleViolationError
from rex_forge.astra.models import AstraParameters
from rex_forge.astra.sim_calculix import run_astra_fea_calculix
from rex_forge.core.models import AgentRole, GateStage
from rex_forge.core.vv_contract import VVContractEngine


ROOT = Path("/home/antigravity/rex-forge")
ASTRA_REQ = ROOT / "projects" / "astra_25kn" / "requirements.yaml"
ASTRA_BASE = ROOT / "projects" / "astra_25kn" / "baseline_params.json"


ASTRA_CDR = ROOT / "projects" / "astra_25kn" / "iter2_params.json"


def test_astra_baseline_exposes_real_expander_failures():
    params = AstraParameters.model_validate_json(ASTRA_BASE.read_text(encoding="utf-8"))
    res = run_astra_cycle_1d(params)
    # Naive V1 baseline must exhibit realistic expander power deficit & thermal overload
    assert res["expander_power_balance"]["power_balance_margin"] < 1.0
    assert res["regen_cooling"]["peak_hot_wall_temp_k"] > 900.0
    assert res["performance_1d"]["pe_pa_ratio"] < 0.50


def test_astra_optimized_expander_cycle_closes():
    params = AstraParameters.model_validate_json(ASTRA_CDR.read_text(encoding="utf-8"))
    res = run_astra_cycle_1d(params)
    vv = res["vv_measurements"]
    assert 24000.0 <= vv["AV-01"] <= 26000.0
    assert vv["AV-02"] >= 290.0
    assert vv["AV-06"] >= 0.55
    assert vv["AV-07"] >= 1.10
    assert vv["AV-10"] <= 850.0


def test_astra_cad_and_calculix_fea(tmp_path: Path):
    params = AstraParameters.model_validate_json(ASTRA_CDR.read_text(encoding="utf-8"))
    cad = build_astra_cad(params, tmp_path)
    assert cad["all_solids_valid"] is True
    assert len(cad["parts"]) == 8
    assert cad["total_interference_mm3"] <= 1.0

    aud = run_astra_audit(params, tmp_path)
    assert aud["all_passed"] is True

    fea = run_astra_fea_calculix(params, tmp_path)
    assert fea["vv_measurements"]["AV-23"] >= 2.0
    assert fea["vv_measurements"]["AV-25"] <= 850.0
    assert fea["vv_measurements"]["AV-26"] <= 650.0


def test_astra_ledger_role_separation_and_antistale(tmp_path: Path):
    shutil.copy(ASTRA_REQ, tmp_path / "requirements.yaml")
    ledger = AstraLedger(tmp_path)
    p1 = AstraParameters.model_validate_json(ASTRA_BASE.read_text(encoding="utf-8"))
    it1 = ledger.create_iteration(p1, summary="Test V1")

    # Dave (CAD) cannot record Vera's CFD result
    with pytest.raises(RoleViolationError):
        ledger.record_vv_result(it1.id, "AV-19", AgentRole.DAVE, 25000.0)

    # Record AV-01 on Iter 1 hash, then create Iter 2 with modified Pc -> AV-01 becomes STALE
    ledger.record_vv_result(it1.id, "AV-01", AgentRole.ANDIE, 25000.0)
    p2 = p1.model_copy(update={"pc_mpa": 5.5})
    it2 = ledger.create_iteration(p2, summary="Test V2")
    matrix = VVContractEngine(ledger).evaluate_matrix(it2.id)
    av01 = next(t for t in matrix["tests"] if t["test_id"] == "AV-01")
    assert av01["status"] == "STALE"

    # Clara cannot advance gate when tests are STALE / NOT_RUN
    with pytest.raises(GateBlockedError):
        VVContractEngine(ledger).advance_gate(GateStage.PDR, AgentRole.CLARA, "Should block", it2.id)
