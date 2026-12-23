"""SQLite Engineering Ledger specialized for Astra-25 (AstraParameters)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from rex_forge.astra.models import AstraParameters
from rex_forge.core.ledger import (
    EngineeringLedger,
    GateBlockedError,
    RoleViolationError,
    compute_dict_diff,
)
from rex_forge.core.models import GateStage


class AstraIterationRecord(BaseModel):
    id: int
    parent_iteration_id: Optional[int] = None
    gate_stage: GateStage = GateStage.CONCEPT
    cad_hash: str = ""
    params: AstraParameters
    param_diff: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""
    created_at: str = ""


def compute_astra_cad_hash(params: AstraParameters, step_files: list[Path] | None = None) -> str:
    """Compute deterministic SHA-256 hash over AstraParameters + generated STEP artifact bytes."""
    h = hashlib.sha256()
    canonical = json.dumps(params.model_dump(), sort_keys=True, separators=(",", ":"))
    h.update(canonical.encode("utf-8"))
    if step_files:
        for p in sorted(step_files, key=lambda x: x.name):
            if p.exists() and p.is_file():
                h.update(p.name.encode("utf-8"))
                h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()[:16]


class AstraLedger(EngineeringLedger):
    """EngineeringLedger subclass using AstraParameters while preserving all V&V & anti-stale contracts."""

    def create_iteration(  # type: ignore[override]
        self,
        params: AstraParameters,
        summary: str = "",
        parent_iteration_id: Optional[int] = None,
        gate_stage: Optional[GateStage] = None,
        cad_hash: str = "",
    ) -> AstraIterationRecord:
        now = datetime.now(timezone.utc).isoformat()
        prev = self.get_iteration(parent_iteration_id) if parent_iteration_id else self.get_latest_iteration()
        param_diff: dict[str, dict[str, Any]] = {}
        inherited_gate = gate_stage or (prev.gate_stage if prev else GateStage.CONCEPT)
        resolved_parent = parent_iteration_id if parent_iteration_id is not None else (prev.id if prev else None)
        if prev is not None:
            param_diff = compute_dict_diff(prev.params.model_dump(), params.model_dump())
        if not cad_hash:
            cad_hash = compute_astra_cad_hash(params)

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO iterations (parent_iteration_id, gate_stage, cad_hash, params_json, param_diff_json, summary, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resolved_parent,
                    inherited_gate.value,
                    cad_hash,
                    params.model_dump_json(),
                    json.dumps(param_diff),
                    summary,
                    now,
                ),
            )
            iter_id = int(cur.lastrowid)

        iter_dir = self.iteration_dir(iter_id)
        (iter_dir / "design_params.json").write_text(
            json.dumps(params.model_dump(), indent=2), encoding="utf-8"
        )
        rec = self.get_iteration(iter_id)
        assert rec is not None
        return rec

    def update_iteration_params(  # type: ignore[override]
        self, iteration_id: int, params: AstraParameters, cad_hash: Optional[str] = None
    ) -> AstraIterationRecord:
        existing = self.get_iteration(iteration_id)
        if existing is None:
            raise ValueError(f"Iteration {iteration_id} not found")
        parent = self.get_iteration(existing.parent_iteration_id) if existing.parent_iteration_id else None
        diff = compute_dict_diff(parent.params.model_dump(), params.model_dump()) if parent else {}
        new_hash = cad_hash or compute_astra_cad_hash(params)
        with self._connect() as conn:
            conn.execute(
                "UPDATE iterations SET params_json = ?, param_diff_json = ?, cad_hash = ? WHERE id = ?",
                (params.model_dump_json(), json.dumps(diff), new_hash, iteration_id),
            )
        iter_dir = self.iteration_dir(iteration_id)
        (iter_dir / "design_params.json").write_text(
            json.dumps(params.model_dump(), indent=2), encoding="utf-8"
        )
        rec = self.get_iteration(iteration_id)
        assert rec is not None
        return rec

    def _row_to_iteration(self, row: sqlite3.Row) -> AstraIterationRecord:  # type: ignore[override]
        return AstraIterationRecord(
            id=int(row["id"]),
            parent_iteration_id=row["parent_iteration_id"],
            gate_stage=GateStage(row["gate_stage"]),
            cad_hash=row["cad_hash"],
            params=AstraParameters.model_validate_json(row["params_json"]),
            param_diff=json.loads(row["param_diff_json"] or "{}"),
            summary=row["summary"],
            created_at=row["created_at"],
        )

    def get_iteration(self, iteration_id: int) -> Optional[AstraIterationRecord]:  # type: ignore[override]
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM iterations WHERE id = ?", (iteration_id,)).fetchone()
            return self._row_to_iteration(row) if row else None

    def get_latest_iteration(self) -> Optional[AstraIterationRecord]:  # type: ignore[override]
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM iterations ORDER BY id DESC LIMIT 1").fetchone()
            return self._row_to_iteration(row) if row else None

    def list_iterations(self) -> list[AstraIterationRecord]:  # type: ignore[override]
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM iterations ORDER BY id ASC").fetchall()
            return [self._row_to_iteration(r) for r in rows]


__all__ = [
    "AstraIterationRecord",
    "AstraLedger",
    "GateBlockedError",
    "RoleViolationError",
    "compute_astra_cad_hash",
]
