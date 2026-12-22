"""Fresh-context snapshot packager and iteration loop helper."""

from __future__ import annotations

from typing import Any

from rex_forge.core.ledger import EngineeringLedger
from rex_forge.core.vv_contract import VVContractEngine


def build_fresh_context_snapshot(ledger: EngineeringLedger, iteration_id: int | None = None) -> dict[str, Any]:
    """Pack a clean, minimal fresh-context snapshot for a newly invoked subagent (no stale chat bloat)."""
    contract = VVContractEngine(ledger)
    matrix = contract.evaluate_matrix(iteration_id)
    it = ledger.get_iteration(matrix["iteration_id"])
    events = ledger.list_events(matrix["iteration_id"])

    failing_or_stale = [
        {
            "test_id": t["test_id"],
            "title": t["title"],
            "owner": t["owner_role"],
            "status": t["status"],
            "measured": t["measured_value"],
            "units": t["units"],
            "threshold": t["threshold"],
            "notes": t["notes"],
        }
        for t in matrix["tests"]
        if t["status"] != "PASS"
    ]

    return {
        "iteration_id": it.id,
        "parent_iteration_id": it.parent_iteration_id,
        "gate_stage": it.gate_stage.value,
        "cad_hash": it.cad_hash,
        "summary": it.summary,
        "params": it.params.model_dump(),
        "param_diff_from_parent": it.param_diff,
        "vv_counts": matrix["counts"],
        "vv_pass_pct": matrix["pass_pct"],
        "non_passing_tests": failing_or_stale,
        "recent_events": [
            {"agent": e.agent_role.value, "type": e.event_type, "summary": e.summary}
            for e in events[-10:]
        ],
    }
