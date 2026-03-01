"""SQLite database initialization and connection management."""
import sqlite3
import os
from pathlib import Path

DEFAULT_DB_PATH = os.environ.get(
    "WARGAME_DB_PATH",
    str(Path(__file__).resolve().parent.parent.parent / "data" / "scenarios.db"),
)

SCHEMA_SQL = """
-- 情境表
CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id TEXT PRIMARY KEY,
    scenario_name TEXT NOT NULL,
    description TEXT DEFAULT '',
    config_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 模擬結果表
CREATE TABLE IF NOT EXISTS simulation_results (
    result_id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id TEXT NOT NULL,
    random_seed INTEGER,
    outcome TEXT CHECK(outcome IN ('ROC_WIN', 'PLA_WIN', 'STALEMATE')),
    survival_days INTEGER,
    roc_final_score REAL,
    end_reason TEXT,
    result_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scenario_id) REFERENCES scenarios(scenario_id) ON DELETE CASCADE
);

-- 戰鬥日誌表（Phase 2 預留）
CREATE TABLE IF NOT EXISTS combat_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL,
    turn INTEGER NOT NULL,
    event_type TEXT,
    event_data TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (result_id) REFERENCES simulation_results(result_id) ON DELETE CASCADE
);

-- 快照表（Phase 2 預留）
CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL,
    turn INTEGER NOT NULL,
    state_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (result_id) REFERENCES simulation_results(result_id) ON DELETE CASCADE
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_results_scenario ON simulation_results(scenario_id);
CREATE INDEX IF NOT EXISTS idx_results_outcome ON simulation_results(outcome);
CREATE INDEX IF NOT EXISTS idx_logs_result ON combat_logs(result_id);
CREATE INDEX IF NOT EXISTS idx_snapshots_result ON snapshots(result_id);
"""


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Get a SQLite connection with WAL mode and foreign keys enabled."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Initialize database with schema."""
    conn = get_connection(db_path)
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {DEFAULT_DB_PATH}")
