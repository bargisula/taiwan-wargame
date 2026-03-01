-- ============================================
-- 台海兵棋推演系統 - SQLite Schema
-- Phase 1: 情境管理
-- ============================================

-- 情境表
CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id TEXT PRIMARY KEY,
    scenario_name TEXT NOT NULL,
    description TEXT DEFAULT '',
    config_json TEXT NOT NULL,      -- 完整情境配置 (JSON)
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
    result_json TEXT,               -- 完整結果 (JSON)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scenario_id) REFERENCES scenarios(scenario_id) ON DELETE CASCADE
);

-- 戰鬥日誌表 (Phase 2)
CREATE TABLE IF NOT EXISTS combat_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL,
    turn INTEGER NOT NULL,
    event_type TEXT,
    event_data TEXT,                -- JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (result_id) REFERENCES simulation_results(result_id) ON DELETE CASCADE
);

-- 快照表 (Phase 2)
CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL,
    turn INTEGER NOT NULL,
    state_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (result_id) REFERENCES simulation_results(result_id) ON DELETE CASCADE
);

-- 戰後報告表 (Phase 3)
CREATE TABLE IF NOT EXISTS aar_reports (
    report_id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL,
    report_type TEXT DEFAULT 'SUMMARY',
    report_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (result_id) REFERENCES simulation_results(result_id) ON DELETE CASCADE
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_results_scenario ON simulation_results(scenario_id);
CREATE INDEX IF NOT EXISTS idx_results_outcome ON simulation_results(outcome);
CREATE INDEX IF NOT EXISTS idx_logs_result ON combat_logs(result_id);
CREATE INDEX IF NOT EXISTS idx_logs_turn ON combat_logs(result_id, turn);
CREATE INDEX IF NOT EXISTS idx_snapshots_result ON snapshots(result_id);
CREATE INDEX IF NOT EXISTS idx_aar_result ON aar_reports(result_id);
