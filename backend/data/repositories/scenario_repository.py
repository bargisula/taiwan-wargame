"""Scenario data repository for SQLite persistence."""
import json
import sqlite3
from datetime import datetime
from typing import Optional

from ..database import get_connection, DEFAULT_DB_PATH
from ..models.scenario import Scenario


class ScenarioRepository:
    """Handles CRUD operations for scenarios in SQLite."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path

    def _conn(self) -> sqlite3.Connection:
        return get_connection(self.db_path)

    # ── Create ─────────────────────────────────────────────────────────────
    def create(self, scenario: Scenario) -> str:
        """Insert a new scenario. Returns scenario_id."""
        config = scenario.model_dump(mode="json", exclude={"created_at"})
        conn = self._conn()
        try:
            conn.execute(
                """INSERT INTO scenarios (scenario_id, scenario_name, description, config_json)
                   VALUES (?, ?, ?, ?)""",
                (
                    scenario.scenario_id,
                    scenario.scenario_name,
                    scenario.description,
                    json.dumps(config, ensure_ascii=False),
                ),
            )
            conn.commit()
            return scenario.scenario_id
        except sqlite3.IntegrityError:
            raise ValueError(f"Scenario '{scenario.scenario_id}' already exists")
        finally:
            conn.close()

    # ── Read ───────────────────────────────────────────────────────────────
    def get_by_id(self, scenario_id: str) -> Optional[Scenario]:
        """Retrieve a scenario by ID."""
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT * FROM scenarios WHERE scenario_id = ?", (scenario_id,)
            ).fetchone()
            if row is None:
                return None
            return self._row_to_scenario(row)
        finally:
            conn.close()

    def list_all(self) -> list[Scenario]:
        """List all scenarios, ordered by creation time desc."""
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM scenarios ORDER BY created_at DESC"
            ).fetchall()
            return [self._row_to_scenario(r) for r in rows]
        finally:
            conn.close()

    # ── Update ─────────────────────────────────────────────────────────────
    def update(self, scenario: Scenario) -> bool:
        """Update an existing scenario. Returns True if updated."""
        config = scenario.model_dump(mode="json", exclude={"created_at"})
        conn = self._conn()
        try:
            cursor = conn.execute(
                """UPDATE scenarios
                   SET scenario_name = ?, description = ?, config_json = ?, updated_at = ?
                   WHERE scenario_id = ?""",
                (
                    scenario.scenario_name,
                    scenario.description,
                    json.dumps(config, ensure_ascii=False),
                    datetime.utcnow().isoformat(),
                    scenario.scenario_id,
                ),
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    # ── Delete ─────────────────────────────────────────────────────────────
    def delete(self, scenario_id: str) -> bool:
        """Delete a scenario by ID. Returns True if deleted."""
        conn = self._conn()
        try:
            cursor = conn.execute(
                "DELETE FROM scenarios WHERE scenario_id = ?", (scenario_id,)
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    # ── Helpers ─────────────────────────────────────────────────────────────
    @staticmethod
    def _row_to_scenario(row: sqlite3.Row) -> Scenario:
        """Convert a database row to a Scenario model."""
        config = json.loads(row["config_json"])
        config["created_at"] = row["created_at"]
        return Scenario(**config)
