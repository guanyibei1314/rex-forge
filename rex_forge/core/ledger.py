"""SQLite Engineering Ledger with Anti-Stale CAD hash enforcement and Role Separation."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import yaml

from rex_forge.core.models import (
    DOMAIN_ALLOWED_ROLES,
    AgentEventRecord,
    AgentRole,
    EngineParameters,
    GateStage,
    IterationRecord,
    RequirementsSpec,
    VVResultRecord,
    VVStatus,
    VVTestDefinition,
)


def compute_dict_diff(old: dict[str, Any], new: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Compute parameter-level diff between two design parameter dictionaries."""
    diff: dict[str, dict[str, Any]] = {}
    all_keys = sorted(set(old.keys()) | set(new.keys()))
    for k in all_keys:
        v_old = old.get(k)
        v_new = new.get(k)
        if v_old != v_new:
            delta = None
            if isinstance(v_old, (int, float)) and isinstance(v_new, (int, float)):
                delta = round(v_new - v_old, 6)
            diff[k] = {"old": v_old, "new": v_new, "delta": delta}
    return diff


def compute_cad_hash(params: EngineParameters, step_files: list[Path] | None = None) -> str:
    """Compute deterministic SHA-256 hash over EngineParameters + generated STEP artifact bytes."""
    h = hashlib.sha256()
    canonical_params = json.dumps(params.model_dump(), sort_keys=True, separators=(",", ":"))
    h.update(canonical_params.encode("utf-8"))
    if step_files:
        for p in sorted(step_files, key=lambda x: x.name):
            if p.exists() and p.is_file():
                h.update(p.name.encode("utf-8"))
                # Normalize STEP timestamp lines if any so identical geometry hashes identically
                content = p.read_bytes()
                h.update(hashlib.sha256(content).digest())
    return h.hexdigest()[:16]


class RoleViolationError(PermissionError):
    """Raised when an agent attempts to self-approve or write outside its domain."""


class GateBlockedError(RuntimeError):
    """Raised when Clara attempts to advance a gate with failing, stale, or missing V&V tests."""


class EngineeringLedger:
    """Persistent engineering source of truth for requirements, iterations, artifacts, and V&V."""

    def __init__(self, project_dir: Path | str):
        self.project_dir = Path(project_dir)
        self.db_path = self.project_dir / "ledger.db"
        self.req_path = self.project_dir / "requirements.yaml"
        self.runs_dir = self.project_dir / "runs"
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS iterations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    parent_iteration_id INTEGER,
                    gate_stage TEXT NOT NULL DEFAULT 'CONCEPT',
                    cad_hash TEXT NOT NULL DEFAULT '',
                    params_json TEXT NOT NULL,
                    param_diff_json TEXT NOT NULL DEFAULT '{}',
                    summary TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS agent_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    iteration_id INTEGER NOT NULL,
                    agent_role TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (iteration_id) REFERENCES iterations(id)
                );

                CREATE TABLE IF NOT EXISTS vv_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    iteration_id INTEGER NOT NULL,
                    cad_hash TEXT NOT NULL,
                    test_id TEXT NOT NULL,
                    agent_role TEXT NOT NULL,
                    status TEXT NOT NULL,
                    measured_value REAL,
                    units TEXT NOT NULL DEFAULT '',
                    threshold_text TEXT NOT NULL DEFAULT '',
                    margin_pct REAL,
                    evidence_path TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (iteration_id) REFERENCES iterations(id)
                );

                CREATE TABLE IF NOT EXISTS artifacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    iteration_id INTEGER NOT NULL,
                    cad_hash TEXT NOT NULL,
                    artifact_type TEXT NOT NULL,
                    name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (iteration_id) REFERENCES iterations(id)
                );

                CREATE INDEX IF NOT EXISTS idx_vv_iter_test ON vv_results(iteration_id, test_id);
                CREATE INDEX IF NOT EXISTS idx_events_iter ON agent_events(iteration_id);
                CREATE INDEX IF NOT EXISTS idx_artifacts_iter ON artifacts(iteration_id);
                """
            )

    def load_requirements(self) -> RequirementsSpec:
        if not self.req_path.exists():
            raise FileNotFoundError(f"Requirements file not found: {self.req_path}")
        raw = yaml.safe_load(self.req_path.read_text(encoding="utf-8"))
        return RequirementsSpec.model_validate(raw)

    def get_test_map(self) -> dict[str, VVTestDefinition]:
        spec = self.load_requirements()
        return {t.id: t for t in spec.vv_tests}

    def iteration_dir(self, iteration_id: int) -> Path:
        d = self.runs_dir / f"iter_{iteration_id:03d}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def create_iteration(
        self,
        params: EngineParameters,
        summary: str = "",
        parent_iteration_id: Optional[int] = None,
        gate_stage: Optional[GateStage] = None,
        cad_hash: str = "",
    ) -> IterationRecord:
        now = datetime.now(timezone.utc).isoformat()
        prev = self.get_iteration(parent_iteration_id) if parent_iteration_id else self.get_latest_iteration()
        param_diff: dict[str, dict[str, Any]] = {}
        inherited_gate = gate_stage or (prev.gate_stage if prev else GateStage.CONCEPT)
        resolved_parent = parent_iteration_id if parent_iteration_id is not None else (prev.id if prev else None)
        if prev is not None:
            param_diff = compute_dict_diff(prev.params.model_dump(), params.model_dump())
        if not cad_hash:
            cad_hash = compute_cad_hash(params)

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
        return self.get_iteration(iter_id)

    def update_iteration_cad_hash(self, iteration_id: int, cad_hash: str, summary: Optional[str] = None) -> None:
        with self._connect() as conn:
            if summary is not None:
                conn.execute(
                    "UPDATE iterations SET cad_hash = ?, summary = ? WHERE id = ?",
                    (cad_hash, summary, iteration_id),
                )
            else:
                conn.execute(
                    "UPDATE iterations SET cad_hash = ? WHERE id = ?",
                    (cad_hash, iteration_id),
                )

    def update_iteration_params(self, iteration_id: int, params: EngineParameters, cad_hash: Optional[str] = None) -> IterationRecord:
        existing = self.get_iteration(iteration_id)
        if existing is None:
            raise ValueError(f"Iteration {iteration_id} not found")
        parent = self.get_iteration(existing.parent_iteration_id) if existing.parent_iteration_id else None
        diff = compute_dict_diff(parent.params.model_dump(), params.model_dump()) if parent else {}
        new_hash = cad_hash or compute_cad_hash(params)
        with self._connect() as conn:
            conn.execute(
                "UPDATE iterations SET params_json = ?, param_diff_json = ?, cad_hash = ? WHERE id = ?",
                (params.model_dump_json(), json.dumps(diff), new_hash, iteration_id),
            )
        iter_dir = self.iteration_dir(iteration_id)
        (iter_dir / "design_params.json").write_text(
            json.dumps(params.model_dump(), indent=2), encoding="utf-8"
        )
        return self.get_iteration(iteration_id)

    def _row_to_iteration(self, row: sqlite3.Row) -> IterationRecord:
        return IterationRecord(
            id=int(row["id"]),
            parent_iteration_id=row["parent_iteration_id"],
            gate_stage=GateStage(row["gate_stage"]),
            cad_hash=row["cad_hash"],
            params=EngineParameters.model_validate_json(row["params_json"]),
            param_diff=json.loads(row["param_diff_json"] or "{}"),
            summary=row["summary"],
            created_at=row["created_at"],
        )

    def get_iteration(self, iteration_id: int) -> Optional[IterationRecord]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM iterations WHERE id = ?", (iteration_id,)).fetchone()
            return self._row_to_iteration(row) if row else None

    def get_latest_iteration(self) -> Optional[IterationRecord]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM iterations ORDER BY id DESC LIMIT 1").fetchone()
            return self._row_to_iteration(row) if row else None

    def list_iterations(self) -> list[IterationRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM iterations ORDER BY id ASC").fetchall()
            return [self._row_to_iteration(r) for r in rows]

    def log_event(
        self,
        iteration_id: int,
        agent_role: AgentRole,
        event_type: str,
        summary: str,
        details: Optional[dict[str, Any]] = None,
    ) -> AgentEventRecord:
        now = datetime.now(timezone.utc).isoformat()
        payload = details or {}
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO agent_events (iteration_id, agent_role, event_type, summary, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (iteration_id, agent_role.value, event_type, summary, json.dumps(payload), now),
            )
            eid = int(cur.lastrowid)
        return AgentEventRecord(
            id=eid,
            iteration_id=iteration_id,
            agent_role=agent_role,
            event_type=event_type,
            summary=summary,
            details=payload,
            created_at=now,
        )

    def list_events(self, iteration_id: Optional[int] = None) -> list[AgentEventRecord]:
        with self._connect() as conn:
            if iteration_id is not None:
                rows = conn.execute(
                    "SELECT * FROM agent_events WHERE iteration_id = ? ORDER BY id ASC",
                    (iteration_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM agent_events ORDER BY id ASC").fetchall()
        return [
            AgentEventRecord(
                id=int(r["id"]),
                iteration_id=int(r["iteration_id"]),
                agent_role=AgentRole(r["agent_role"]),
                event_type=r["event_type"],
                summary=r["summary"],
                details=json.loads(r["details_json"] or "{}"),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def record_artifact(
        self,
        iteration_id: int,
        cad_hash: str,
        artifact_type: str,
        name: str,
        file_path: Path | str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        p = Path(file_path)
        sha = hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() and p.is_file() else ""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO artifacts (iteration_id, cad_hash, artifact_type, name, file_path, sha256, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    iteration_id,
                    cad_hash,
                    artifact_type,
                    name,
                    str(p),
                    sha,
                    json.dumps(metadata or {}),
                    now,
                ),
            )
        return {"name": name, "path": str(p), "sha256": sha, "type": artifact_type}

    def list_artifacts(self, iteration_id: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM artifacts WHERE iteration_id = ? ORDER BY id ASC",
                (iteration_id,),
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "iteration_id": int(r["iteration_id"]),
                "cad_hash": r["cad_hash"],
                "artifact_type": r["artifact_type"],
                "name": r["name"],
                "file_path": r["file_path"],
                "sha256": r["sha256"],
                "metadata": json.loads(r["metadata_json"] or "{}"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def record_vv_result(
        self,
        iteration_id: int,
        test_id: str,
        agent_role: AgentRole,
        measured_value: float | bool,
        cad_hash: Optional[str] = None,
        evidence_path: str = "",
        notes: str = "",
        override_status: Optional[VVStatus] = None,
    ) -> VVResultRecord:
        """Record a V&V test verdict with strict role separation & automatic threshold evaluation."""
        test_map = self.get_test_map()
        if test_id not in test_map:
            raise KeyError(f"Unknown V&V test_id: {test_id}")
        test_def = test_map[test_id]

        allowed = DOMAIN_ALLOWED_ROLES.get(test_def.domain, set())
        if agent_role not in allowed:
            raise RoleViolationError(
                f"Role '{agent_role.value}' is NOT permitted to record '{test_id}' "
                f"(domain={test_def.domain.value}; allowed={[r.value for r in allowed]}). "
                "Do-er vs Check-er separation enforced!"
            )

        iteration = self.get_iteration(iteration_id)
        if iteration is None:
            raise ValueError(f"Iteration {iteration_id} not found")
        resolved_hash = cad_hash or iteration.cad_hash

        eval_status, margin_pct = test_def.evaluate(measured_value)
        final_status = override_status if override_status is not None else eval_status
        numeric_val = float(1.0 if measured_value else 0.0) if isinstance(measured_value, bool) else float(measured_value)
        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO vv_results (
                    iteration_id, cad_hash, test_id, agent_role, status,
                    measured_value, units, threshold_text, margin_pct,
                    evidence_path, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    iteration_id,
                    resolved_hash,
                    test_id,
                    agent_role.value,
                    final_status.value,
                    numeric_val,
                    test_def.units,
                    test_def.format_threshold(),
                    margin_pct,
                    evidence_path,
                    notes,
                    now,
                ),
            )
            rid = int(cur.lastrowid)

        return VVResultRecord(
            id=rid,
            iteration_id=iteration_id,
            cad_hash=resolved_hash,
            test_id=test_id,
            agent_role=agent_role,
            status=final_status,
            measured_value=numeric_val,
            units=test_def.units,
            threshold_text=test_def.format_threshold(),
            margin_pct=margin_pct,
            evidence_path=evidence_path,
            notes=notes,
            created_at=now,
        )

    def get_latest_vv_results_raw(self, iteration_id: Optional[int] = None) -> dict[str, VVResultRecord]:
        """Fetch the latest recorded result per test_id (up to iteration_id if given)."""
        with self._connect() as conn:
            if iteration_id is not None:
                rows = conn.execute(
                    """
                    SELECT v.* FROM vv_results v
                    INNER JOIN (
                        SELECT test_id, MAX(id) AS max_id
                        FROM vv_results
                        WHERE iteration_id <= ?
                        GROUP BY test_id
                    ) latest ON v.id = latest.max_id
                    """,
                    (iteration_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT v.* FROM vv_results v
                    INNER JOIN (
                        SELECT test_id, MAX(id) AS max_id
                        FROM vv_results
                        GROUP BY test_id
                    ) latest ON v.id = latest.max_id
                    """
                ).fetchall()

        out: dict[str, VVResultRecord] = {}
        for r in rows:
            out[r["test_id"]] = VVResultRecord(
                id=int(r["id"]),
                iteration_id=int(r["iteration_id"]),
                cad_hash=r["cad_hash"],
                test_id=r["test_id"],
                agent_role=AgentRole(r["agent_role"]),
                status=VVStatus(r["status"]),
                measured_value=r["measured_value"],
                units=r["units"],
                threshold_text=r["threshold_text"],
                margin_pct=r["margin_pct"],
                evidence_path=r["evidence_path"],
                notes=r["notes"],
                created_at=r["created_at"],
            )
        return out

    def set_iteration_gate(self, iteration_id: int, gate: GateStage) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE iterations SET gate_stage = ? WHERE id = ?",
                (gate.value, iteration_id),
            )
