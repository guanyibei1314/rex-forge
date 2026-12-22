"""Unit tests for EngineeringLedger, Anti-Stale CAD Hash Lock, Role Separation, and PDR/CDR Gate Blocking."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from rex_forge.core.decision_tree import build_decision_tree
from rex_forge.core.ledger import EngineeringLedger, GateBlockedError, RoleViolationError
from rex_forge.core.models import AgentRole, EngineParameters, GateStage, VVStatus
from rex_forge.core.vv_contract import VVContractEngine

REQ_SRC = Path("/home/antigravity/rex-forge/projects/rex_5kn/requirements.yaml")


@pytest.fixture
def tmp_ledger(tmp_path: Path) -> EngineeringLedger:
    shutil.copy(REQ_SRC, tmp_path / "requirements.yaml")
    return EngineeringLedger(tmp_path)


def test_role_separation_prevents_self_grading(tmp_ledger: EngineeringLedger) -> None:
    """Dave (CAD) must NEVER be allowed to record Vera's CFD/FEA or Forge's DFM/Visual verdicts."""
    it = tmp_ledger.create_iteration(EngineParameters(), summary="V1")
    with pytest.raises(RoleViolationError):
        tmp_ledger.record_vv_result(it.id, "VV-15", AgentRole.DAVE, 5000.0)
    with pytest.raises(RoleViolationError):
        tmp_ledger.record_vv_result(it.id, "VV-30", AgentRole.DAVE, True)
    with pytest.raises(RoleViolationError):
        tmp_ledger.record_vv_result(it.id, "VV-32", AgentRole.VERA, True)
    # Valid owners succeed
    rec = tmp_ledger.record_vv_result(it.id, "VV-15", AgentRole.VERA, 5010.0)
    assert rec.status == VVStatus.PASS


def test_anti_stale_cad_hash_guard(tmp_ledger: EngineeringLedger) -> None:
    """Tests recorded on Iter 1's cad_hash MUST automatically become STALE when Iter 2 changes parameters."""
    p1 = EngineParameters(throat_diameter_mm=40.0)
    it1 = tmp_ledger.create_iteration(p1, summary="V1")
    tmp_ledger.record_vv_result(it1.id, "VV-15", AgentRole.VERA, 5000.0, cad_hash=it1.cad_hash)

    contract = VVContractEngine(tmp_ledger)
    m1 = contract.evaluate_matrix(it1.id)
    vv15_1 = next(t for t in m1["tests"] if t["test_id"] == "VV-15")
    assert vv15_1["status"] == "PASS"

    # Create Iter 2 with modified throat -> different cad_hash!
    p2 = EngineParameters(throat_diameter_mm=44.0)
    it2 = tmp_ledger.create_iteration(p2, summary="V2 throat resized")
    assert it2.cad_hash != it1.cad_hash
    assert "throat_diameter_mm" in it2.param_diff

    m2 = contract.evaluate_matrix(it2.id)
    vv15_2 = next(t for t in m2["tests"] if t["test_id"] == "VV-15")
    assert vv15_2["status"] == "STALE"
    assert m2["counts"]["STALE"] >= 1


def test_gate_blocked_until_all_tests_pass_on_current_hash(tmp_ledger: EngineeringLedger) -> None:
    """Clara cannot advance to PDR/CDR with missing or failing tests; non-Clara roles are always blocked."""
    it = tmp_ledger.create_iteration(EngineParameters(), summary="V1")
    contract = VVContractEngine(tmp_ledger)

    with pytest.raises(RoleViolationError):
        contract.advance_gate(GateStage.PDR, AgentRole.DAVE, "Unauthorized", it.id)

    with pytest.raises(GateBlockedError):
        contract.advance_gate(GateStage.PDR, AgentRole.CLARA, "Incomplete V&V", it.id)

    # Pass all PDR tests on current cad_hash
    spec = tmp_ledger.load_requirements()
    for t in spec.vv_tests:
        if t.required_for_gate == GateStage.PDR:
            val = t.expected_bool if t.expected_bool is not None else (
                0.5 * ((t.min_value or 0.0) + (t.max_value or 10.0))
            )
            tmp_ledger.record_vv_result(it.id, t.id, t.owner_role, val, cad_hash=it.cad_hash)

    res = contract.advance_gate(GateStage.PDR, AgentRole.CLARA, "All PDR tests verified", it.id)
    assert res["eligible"] is True
    assert tmp_ledger.get_iteration(it.id).gate_stage == GateStage.PDR

    # CDR must still be blocked until all CDR tests pass!
    with pytest.raises(GateBlockedError):
        contract.advance_gate(GateStage.CDR, AgentRole.CLARA, "CDR still incomplete", it.id)

    tree = build_decision_tree(tmp_ledger)
    assert len(tree["nodes"]) == 1
    assert tree["nodes"][0]["gate_stage"] == "PDR"
