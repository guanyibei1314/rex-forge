"""Decision tree builder for visualizing multi-iteration hardware convergence."""

from __future__ import annotations

from typing import Any

from rex_forge.core.ledger import EngineeringLedger
from rex_forge.core.vv_contract import VVContractEngine


def build_decision_tree(ledger: EngineeringLedger) -> dict[str, Any]:
    """Build a traceable DAG of iterations, parameter diffs, V&V outcomes, and agent decisions."""
    contract = VVContractEngine(ledger)
    iterations = ledger.list_iterations()
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    prev_statuses: dict[str, str] = {}

    for it in iterations:
        matrix = contract.evaluate_matrix(it.id)
        events = ledger.list_events(it.id)

        curr_statuses = {t["test_id"]: t["status"] for t in matrix["tests"]}
        newly_passed = sorted(
            tid for tid, st in curr_statuses.items()
            if st == "PASS" and prev_statuses.get(tid) != "PASS"
        )
        regressed = sorted(
            tid for tid, st in curr_statuses.items()
            if st == "FAIL" and prev_statuses.get(tid) == "PASS"
        )
        still_failing = sorted(
            tid for tid, st in curr_statuses.items()
            if st == "FAIL"
        )

        # Extract key scalar telemetry from V&V matrix for quick card display
        by_id = {t["test_id"]: t for t in matrix["tests"]}
        kpis = {
            "thrust_cfd_n": by_id.get("VV-15", {}).get("measured_value"),
            "mach_diamonds": by_id.get("VV-18", {}).get("measured_value"),
            "min_fos": min(
                [v for v in [
                    by_id.get("VV-22", {}).get("measured_value"),
                    by_id.get("VV-23", {}).get("measured_value"),
                    by_id.get("VV-24", {}).get("measured_value"),
                ] if v is not None],
                default=None,
            ),
            "throat_temp_k": by_id.get("VV-27", {}).get("measured_value"),
            "bom_cost_usd": by_id.get("VV-31", {}).get("measured_value"),
        }

        nodes.append(
            {
                "id": it.id,
                "parent_id": it.parent_iteration_id,
                "gate_stage": it.gate_stage.value,
                "cad_hash": it.cad_hash,
                "summary": it.summary,
                "created_at": it.created_at,
                "params": it.params.model_dump(),
                "param_diff": it.param_diff,
                "counts": matrix["counts"],
                "pass_pct": matrix["pass_pct"],
                "all_passed": matrix["all_passed"],
                "newly_passed": newly_passed,
                "regressed": regressed,
                "still_failing": still_failing,
                "kpis": kpis,
                "events": [e.model_dump() for e in events],
            }
        )

        if it.parent_iteration_id is not None:
            edges.append(
                {
                    "from": it.parent_iteration_id,
                    "to": it.id,
                    "changed_params": list(it.param_diff.keys()),
                    "newly_passed_count": len(newly_passed),
                    "regressed_count": len(regressed),
                }
            )
        prev_statuses = curr_statuses

    return {"nodes": nodes, "edges": edges}
