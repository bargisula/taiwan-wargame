# 🗺️ 台海兵棋推演系統
### Taiwan Strait Wargame Simulation — v4.0

> **不是遊戲。是決策工具。**
> 用統計方法回答那個沒有人敢正面回答的問題：台海衝突，誰會贏？

> **這是精簡版（mvp-clean 分支）**：只保留「情境輸入 → 戰鬥引擎 → 蒙地卡羅」這條最小可信路徑，
> 拿掉了 RL 強化學習分析（黑箱，跟「方法論透明」的目標衝突）與情報知識庫（跟兵推無關的獨立功能）。
> 這兩塊功能完整保留在 `engine-credibility-foundation` 分支，之後有需要可以再接回來。

---

## 這個系統在做什麼

把台海衝突從「政治口號」變成「可量化的分析」。

系統模擬兩棲登陸、空海交戰、後勤消耗、能源封鎖、國際介入、核武脅迫的完整作戰流程。透過蒙地卡羅統計跑出勝率分布，每個決策規則都寫在可審閱的設定檔裡，不是黑箱模型。

**輸出的不是預測，是機率與條件。** 改變一個假設，勝率立刻重新計算。

---

## 核心功能

### 🎲 蒙地卡羅模擬
200 組隨機種子，對同一情境跑出統計分布。
輸出：ROC 勝率 ± 信賴區間、平均戰爭持續天數、各勝負條件觸發率。
不是單次結果，是結構性規律。

### 🧪 敏感度分析
系統性改變單一參數（防空效能 ±20%、彈藥補給速率、美軍介入時機），觀察勝率如何漂移。
找出真正的關鍵變數——哪個參數動一下，結果就翻盤。

### 🔀 反事實分析
「如果 PLA 第一天就封鎖能源呢？」
「如果裝甲旅部署在南部而不是北部呢？」
多變數情境切換，即時比較結果差異。

### 📋 情境管理（33 個預設情境）
從 2024 封鎖演習到 2027 全面登陸，涵蓋主流評估框架。
支援自訂情境參數，可調整 PLA 兵力投入規模、颱風季節、美日介入假設。

### 🗺️ 互動式戰場地圖
GeoJSON 台灣地圖，標示雙方部隊位置、關鍵設施（機場、軍港、雷達、飛彈基地）、區域戰力分布。
支援縮放分層顯示：預設只顯示核心設施，放大後才呈現次要目標。

---

## 模擬涵蓋的作戰要素

| 要素 | 說明 |
|------|------|
| 🌀 颱風動態路徑 | 沿真實路徑移動，Haversine 距離計算各地區影響係數，影響空軍出擊與登陸難度 |
| ☢️ 核武評估 | PLA 登陸部隊被大規模反推時，觸發核武脅迫評估，產生 NUCLEAR_COERCION 結局 |
| 🎯 斬首行動 | 三階段政治瓦解（電磁壓制 → 精準打擊 → 特種滲透），可觸發 POLITICAL_COLLAPSE |
| ⛽ 能源封鎖 | 模擬 LNG 儲備耗盡過程，能源歸零後士氣下滑觸發 ECONOMIC_SURRENDER |
| 🌐 國際介入 | 美日介入機率依時間與局勢動態變化，可介入 or 不介入對比分析 |
| 🏖️ 兩棲登陸 | 三種 PLA 登陸模板（北部 / 中部 / 南部），配合灘頭建立與地面推進機制 |

---

## 11 個勝負條件

| 優先 | 結局 | 觸發條件 |
|------|------|---------|
| 1 | PLA_WIN | 台北淪陷 |
| 2 | ROC_WIN | PLA 運輸艦全滅 |
| 3 | PLA_WIN | ROC 士氣崩潰 |
| 4 | ROC_WIN | PLA 士氣崩潰 |
| 5 | PLA_WIN | ROC 彈藥耗盡 |
| 6 | ROC_WIN | PLA 彈藥耗盡 |
| 7 | POLITICAL_COLLAPSE | 斬首行動成功 |
| 8 | ECONOMIC_SURRENDER | 能源封鎖投降 |
| 9 | NUCLEAR_COERCION | 核武脅迫停火 |
| 10 | ROC_WIN | 台北守住（達時限） |
| 11 | NEGOTIATED_CEASEFIRE | 談判停火 |

---

## 基準情境統計結果

不在這裡放死數字——**引擎還在調整，寫死的數字會像上一版一樣過時**。
自己跑一次，30 秒內拿到當下版本的真實結果（見下方快速啟動）。

---

## 快速啟動

### 方式一：CLI（跑分析、寫報告用這個）

**前置需求**：Python 3.11+

```bash
cd taiwan-wargame
pip install -r backend/requirements.txt
python run.py backend/scenarios/baseline_2026.yaml --runs 200 --seed 42
```

輸出：終端機摘要 + `reports/` 底下一份 JSON（完整統計，供重現驗證）
與一份 Markdown（可直接貼進報告的摘要草稿，含情境設定/方法論/結果/侷限）。

固定 `--seed` 才能重現同一組結果；不指定則每次跑會有正常的蒙地卡羅抽樣誤差。

### 方式二：完整互動網頁（探索情境、視覺化用）

**前置需求**：Python 3.11+、Node.js 18+

```bash
# 後端
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000

# 前端（另開終端機）
cd frontend
npm install
npm run dev
```

瀏覽器開啟 `http://localhost:5173`

---

## 技術棧

- **後端**：Python 3.11 · FastAPI · Pydantic · DuckDB · NumPy · PyYAML
- **前端**：React 18 · Vite · Tailwind CSS · Recharts
- **地圖**：GeoJSON（台灣行政區 + 關鍵設施圖層）

---

## 免責聲明

本系統為純學術研究工具。所有數值、情境與模型假設均為研究目的設計，不代表任何實際軍事評估或政策立場。

---
---

# 🗺️ Taiwan Strait Wargame Simulation
### v4.0 — Quantified Conflict Analysis

> **Not a game. A decision-support tool.**
> Using statistical simulation to answer the question no one dares answer directly: who wins a Taiwan Strait conflict?

> **This is the mvp-clean branch**: only the minimal credible path — scenario input →
> combat engine → Monte Carlo. Reinforcement-learning analysis (a black box, at odds with
> the transparency goal) and the intel database (an unrelated feature) are cut here, but
> fully intact on the `engine-credibility-foundation` branch if needed later.

---

## What This System Does

It turns geopolitical rhetoric into quantifiable analysis.

The system simulates the full arc of a cross-strait military conflict — amphibious landings, air-naval combat, logistics attrition, energy blockades, international intervention, and nuclear coercion. Monte Carlo statistics produce win-rate distributions, and every decision rule lives in a reviewable config file, not a black box.

**The output isn't a prediction. It's probability and conditions.** Change one assumption, and the win rate recalculates immediately.

---

## Core Features

### 🎲 Monte Carlo Simulation
200 random seeds, same scenario, statistical distribution as output.
Produces: ROC win rate ± confidence interval, average war duration, trigger rates for each victory condition.
Not a single outcome — structural patterns across hundreds of parallel realities.

### 🧪 Sensitivity Analysis
Systematically vary one parameter at a time — air defense effectiveness ±20%, resupply rate, US intervention timing — and observe how win rates shift.
Identify the true pivot variables: which single change flips the outcome.

### 🔀 Counterfactual Analysis
*What if PLA blockades energy infrastructure on Day 1?*
*What if armored brigades deploy south instead of north?*
Multi-variable scenario switching with instant result comparison.

### 📋 Scenario Management (33 presets)
From the 2024 blockade exercises to full-scale 2027 amphibious invasion — covering mainstream analytical frameworks.
Fully customizable: PLA force commitment level, typhoon season, US-Japan intervention assumptions.

### 🗺️ Interactive Battlefield Map
GeoJSON Taiwan map with unit positions, key facilities (airfields, naval bases, radar stations, missile sites), and regional force distribution.
Layered display: core strategic facilities shown by default, secondary targets revealed on zoom.

---

## Simulated Combat Dimensions

| Element | Description |
|---------|-------------|
| 🌀 Dynamic Typhoon Tracks | Real-path typhoon movement; Haversine distance calculates regional impact on air sorties and amphibious difficulty |
| ☢️ Nuclear Evaluation | When PLA landing forces face large-scale reversal, triggers nuclear coercion assessment → NUCLEAR_COERCION outcome |
| 🎯 Decapitation Strike | Three-phase political collapse sequence (EW suppression → precision strike → special operations) → POLITICAL_COLLAPSE |
| ⛽ Energy Blockade | Simulates LNG reserve depletion; morale collapse when energy hits zero → ECONOMIC_SURRENDER |
| 🌐 International Intervention | US-Japan intervention probability shifts dynamically by time and battlefield conditions |
| 🏖️ Amphibious Landing | Three PLA landing templates (north / central / south); beachhead establishment and ground advance mechanics |

---

## 11 Victory Conditions

| Priority | Outcome | Trigger |
|----------|---------|---------|
| 1 | PLA_WIN | Taipei falls |
| 2 | ROC_WIN | All PLA transport fleets destroyed |
| 3 | PLA_WIN | ROC morale collapse |
| 4 | ROC_WIN | PLA morale collapse |
| 5 | PLA_WIN | ROC ammunition exhausted |
| 6 | ROC_WIN | PLA ammunition exhausted |
| 7 | POLITICAL_COLLAPSE | Decapitation strike succeeds |
| 8 | ECONOMIC_SURRENDER | Energy blockade forces surrender |
| 9 | NUCLEAR_COERCION | Nuclear coercion ceasefire |
| 10 | ROC_WIN | Taipei holds (time limit reached) |
| 11 | NEGOTIATED_CEASEFIRE | Negotiated ceasefire |

---

## Baseline Scenario Results

No hardcoded numbers here — **the engine is still being refined, and a pinned number goes
stale exactly like the last one did**. Run it yourself and get the current build's real
output in under a minute (see Quick Start below).

---

## Quick Start

### Option 1: CLI (use this for analysis / report writing)

**Requirements**: Python 3.11+

```bash
cd taiwan-wargame
pip install -r backend/requirements.txt
python run.py backend/scenarios/baseline_2026.yaml --runs 200 --seed 42
```

Outputs a terminal summary plus, under `reports/`, a JSON file (full stats, for
reproducibility) and a Markdown file (a report-ready draft with scenario setup,
methodology, results, and limitations).

Pin `--seed` to reproduce the exact same result; omit it and reruns will show normal
Monte Carlo sampling variance.

### Option 2: Full interactive web app (for exploring scenarios visually)

**Requirements**: Python 3.11+, Node.js 18+

```bash
# Backend
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Stack

- **Backend**: Python 3.11 · FastAPI · Pydantic · DuckDB · NumPy · PyYAML
- **Frontend**: React 18 · Vite · Tailwind CSS · Recharts
- **Map**: GeoJSON (Taiwan administrative regions + key facilities layer)

---

## Disclaimer

This system is a purely academic research tool. All numerical values, scenarios, and model assumptions are designed for research purposes only and do not represent any actual military assessment or policy position.
