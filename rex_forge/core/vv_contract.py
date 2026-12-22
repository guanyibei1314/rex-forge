"""V&V Contract Engine: Anti-Stale CAD hash locking and PDR/CDR gate enforcement."""

from __future__ import annotations

from typing import Any, Optional

from rex_forge.core.ledger import EngineeringLedger, GateBlockedError, RoleViolationError
from rex_forge.core.models import AgentRole, GateStage, VVStatus

GATE_ORDER = [
    GateStage.CONCEPT,
    GateStage.PDR,
    GateStage.CDR,
    GateStage.READY_FOR_HOTFIRE,
]


def _gate_rank(g: GateStage) -> int:
    return GATE_ORDER.index(g)


class VVContractEngine:
    """Evaluates live V&V status against the exact CAD hash of an iteration."""

    def __init__(self, ledger: EngineeringLedger):
        self.ledger = ledger

    def evaluate_matrix(self, iteration_id: Optional[int] = None) -> dict[str, Any]:
        """Compute full V&V matrix for an iteration, marking out-of-date cad_hash entries STALE."""
        spec = self.ledger.load_requirements()
        iteration = (
            self.ledger.get_iteration(iteration_id)
            if iteration_id is not None
            else self.ledger.get_latest_iteration()
        )
        if iteration is None:
            raise ValueError("No iterations exist in the ledger yet.")

        raw_results = self.ledger.get_latest_vv_results_raw(iteration.id)
        rows: list[dict[str, Any]] = []
        counts = {s.value: 0 for s in VVStatus}

        for test_def in spec.vv_tests:
            rec = raw_results.get(test_def.id)
            if rec is None:
                eff_status = VVStatus.NOT_RUN
                stale_reason = ""
            elif rec.cad_hash != iteration.cad_hash:
                eff_status = VVStatus.STALE
                stale_reason = (
                    f"Tested on outdated CAD hash {rec.cad_hash} "
                    f"(iter {rec.iteration_id}); current CAD hash is {iteration.cad_hash}"
                )
            else:
                eff_status = rec.status
                stale_reason = ""

            counts[eff_status.value] += 1
            rows.append(
                {
                    "test_id": test_def.id,
                    "parent_req_id": test_def.parent_req_id,
                    "title": test_def.title,
                    "domain": test_def.domain.value,
                    "owner_role": test_def.owner_role.value,
                    "required_for_gate": test_def.required_for_gate.value,
                    "threshold": test_def.format_threshold(),
                    "units": test_def.units,
                    "status": eff_status.value,
                    "raw_status": rec.status.value if rec else VVStatus.NOT_RUN.value,
                    "measured_value": rec.measured_value if rec else None,
                    "margin_pct": rec.margin_pct if rec else None,
                    "recorded_cad_hash": rec.cad_hash if rec else "",
                    "current_cad_hash": iteration.cad_hash,
                    "recorded_iteration_id": rec.iteration_id if rec else None,
                    "recorded_by": rec.agent_role.value if rec else "",
                    "evidence_path": rec.evidence_path if rec else "",
                    "notes": stale_reason or (rec.notes if rec else ""),
                }
            )

        total = len(rows)
        pass_pct = round((counts["PASS"] / total) * 100.0, 1) if total else 0.0

        # Per top-level requirement rollup
        req_rollups: list[dict[str, Any]] = []
        for req in spec.top_level_requirements:
            children = [r for r in rows if r["parent_req_id"] == req.id]
            passed = sum(1 for c in children if c["status"] == "PASS")
            failed = sum(1 for c in children if c["status"] == "FAIL")
            stale = sum(1 for c in children if c["status"] == "STALE")
            not_run = sum(1 for c in children if c["status"] == "NOT_RUN")
            if failed > 0:
                r_status = "FAIL"
            elif stale > 0:
                r_status = "STALE"
            elif not_run > 0:
                r_status = "INCOMPLETE"
            else:
                r_status = "PASS"
            req_rollups.append(
                {
                    "id": req.id,
                    "title": req.title,
                    "description": req.description,
                    "status": r_status,
                    "total": len(children),
                    "passed": passed,
                    "failed": failed,
                    "stale": stale,
                    "not_run": not_run,
                }
            )

        return {
            "iteration_id": iteration.id,
            "gate_stage": iteration.gate_stage.value,
            "cad_hash": iteration.cad_hash,
            "total_tests": total,
            "counts": counts,
            "pass_pct": pass_pct,
            "all_passed": counts["PASS"] == total and total > 0,
            "requirements": req_rollups,
            "tests": rows,
        }

    def check_gate_eligibility(self, target_gate: GateStage, iteration_id: Optional[int] = None) -> dict[str, Any]:
        """Check whether all tests required up to target_gate pass on the exact current cad_hash."""
        matrix = self.evaluate_matrix(iteration_id)
        target_rank = _gate_rank(target_gate)

        blockers: list[dict[str, Any]] = []
        applicable = 0
        for row in matrix["tests"]:
            req_gate = GateStage(row["required_for_gate"])
            if _gate_rank(req_gate) <= target_rank:
                applicable += 1
                if row["status"] != VVStatus.PASS.value:
                    blockers.append(
                        {
                            "test_id": row["test_id"],
                            "title": row["title"],
                            "owner_role": row["owner_role"],
                            "status": row["status"],
                            "measured_value": row["measured_value"],
                            "threshold": row["threshold"],
                            "notes": row["notes"],
                        }
                    )

        return {
            "iteration_id": matrix["iteration_id"],
            "cad_hash": matrix["cad_hash"],
            "target_gate": target_gate.value,
            "applicable_tests": applicable,
            "eligible": len(blockers) == 0 and applicable > 0,
            "blocker_count": len(blockers),
            "blockers": blockers,
        }

    def advance_gate(
        self,
        target_gate: GateStage,
        agent_role: AgentRole,
        rationale: str,
        iteration_id: Optional[int] = None,
    ) -> dict[str, Any]:
        """Only Clara (Chief Engineer) can advance a design gate, and only with 0 blockers."""
        if agent_role != AgentRole.CLARA:
            raise RoleViolationError(
                f"Only Clara (Chief Engineer) may advance design gates; got '{agent_role.value}'."
            )

        check = self.check_gate_eligibility(target_gate, iteration_id)
        if not check["eligible"]:
            blocker_ids = [f"{b['test_id']}({b['status']})" for b in check["blockers"][:10]]
            raise GateBlockedError(
                f"Cannot advance to {target_gate.value} on iter {check['iteration_id']} "
                f"(cad_hash={check['cad_hash']}): {check['blocker_count']} blocking tests: "
                + ", ".join(blocker_ids)
            )

        self.ledger.set_iteration_gate(check["iteration_id"], target_gate)
        self.ledger.log_event(
            iteration_id=check["iteration_id"],
            agent_role=AgentRole.CLARA,
            event_type="GATE_TRANSITION",
            summary=f"Approved gate transition to {target_gate.value} (cad_hash={check['cad_hash']})",
            details={"target_gate": target_gate.value, "rationale": rationale, "applicable_tests": check["applicable_tests"]},
        )
        return check
