# 🗺️ 台海兵棋推演系統
### Taiwan Strait Wargame Simulation — v3.0

> 以蒙地卡羅模擬為核心的台海衝突兵棋推演系統，用於政策評估與情境分析。

---

## 系統簡介

本系統模擬台灣海峽軍事衝突，涵蓋兩棲登陸、空海戰鬥、後勤補給、地緣政治介入等完整作戰要素。透過蒙地卡羅方法（200 組亂數種子）對不同情境進行統計分析，輸出 ROC 勝率、平均持續天數、各勝負條件觸發率等指標。

**這不是遊戲，是研究分析工具。**

---

## 功能亮點

| 功能 | 說明 |
|------|------|
| 🌀 **颱風動態路徑** | 颱風沿真實路徑移動，以 Haversine 距離計算各地區影響係數，影響空軍出擊、海軍效能與登陸難度 |
| ☢️ **核武選項** | PLA 登陸部隊被大規模反推時，評估是否對美軍航母發動核打擊，觸發 NUCLEAR_COERCION 結局 |
| 🎯 **斬首行動** | 三階段政治瓦解策略（電磁壓制 → 精準打擊 → 特種滲透），可觸發 POLITICAL_COLLAPSE |
| ⛽ **封鎖能源系統** | 模擬台灣 LNG 儲備耗盡過程，能源歸零後士氣下滑觸發 ECONOMIC_SURRENDER |
| 📊 **蒙地卡羅統計** | 200 組種子，輸出勝率分佈與 ±1σ 信賴區間 |

---

## 系統架構

```
taiwan-wargame/
├── backend/                    # Python FastAPI 後端
│   ├── api/                    # REST API 路由
│   ├── core/
│   │   ├── simulation_engine.py   # 主引擎（13 階段 / 回合）
│   │   ├── combat/                # 戰鬥解算（消耗戰、兩棲、空戰）
│   │   └── monte_carlo.py         # 蒙地卡羅執行器
│   ├── config/
│   │   ├── combat_config.yaml     # 所有戰鬥係數
│   │   ├── oob_config.yaml        # 雙方部隊編成（30 個單位）
│   │   ├── terrain_config.yaml    # 地形定義與灘頭登陸區
│   │   └── victory_config.yaml    # 勝負判定閾值
│   ├── scenarios/              # 33 個預設情境（YAML）
│   └── requirements.txt
├── frontend/                   # React + Vite 前端
│   └── src/
│       ├── pages/
│       │   ├── Methodology.jsx    # 完整方法論文件（互動式）
│       │   ├── Simulation.jsx     # 戰鬥模擬頁
│       │   ├── MonteCarlo.jsx     # 蒙地卡羅頁
│       │   └── Analysis.jsx       # 進階分析
│       └── components/            # 互動式台灣地圖、情境管理等
├── data/
│   ├── taiwan_map.geojson      # 台灣地圖資料
│   └── facilities.geojson      # 關鍵設施座標
└── methodology.html            # 獨立方法論文件（無需啟動系統）
```

---

## 快速啟動

### 前置需求
- Python 3.11+
- Node.js 18+

### 後端
```bash
cd taiwan-wargame
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### 前端
```bash
cd taiwan-wargame/frontend
npm install
npm run dev
```

瀏覽器開啟 `http://localhost:5173`

---

## 模擬機制概要

### 時間結構
- 每 3 回合 = 1 天，最多 90 回合（30 天）
- 每回合依序執行 13 個階段

### 13 個戰鬥階段
```
0. 颱風路徑移動    1. 天氣判定        2. 國際介入
3. 事件引擎        4. 飛彈前置打擊    5. 空降投送
6. 空戰            7. 海上交戰        8. 兩棲登陸
9. 地面戰鬥        10. 後勤回合       11. 斬首行動
12. 封鎖能源消耗   13. 核武評估
```

### 11 個勝負條件（依優先順序）
| 優先 | 結局 | 說明 |
|------|------|------|
| 1 | PLA_WIN | 台北淪陷 |
| 2 | ROC_WIN | PLA 運輸艦全滅 |
| 3 | PLA_WIN | ROC 士氣崩潰 |
| 4 | ROC_WIN | PLA 士氣崩潰 |
| 5 | PLA_WIN | ROC 彈藥耗盡 |
| 6 | ROC_WIN | PLA 彈藥耗盡 |
| 7 | POLITICAL_COLLAPSE | 斬首成功 |
| 8 | ECONOMIC_SURRENDER | 能源封鎖投降 |
| 9 | NUCLEAR_COERCION | 核武脅迫停火 |
| 10 | ROC_WIN | 台北守住（時限） |
| 11 | NEGOTIATED_CEASEFIRE | 談判停火 |

---

## 初始兵力編成（OOB）

**ROC（16 個單位）**：3 個師級地面部隊、裝甲旅、砲兵群、防空旅、空軍聯隊、3 個海軍艦隊、2 個潛艦中隊、佈雷艦隊、2 個岸置飛彈群

**PLA（14 個初始單位 + 3 種登陸模板）**：空降旅、火箭軍、空軍師、火箭炮團、2 個打擊艦群、2 個航母群（山東/福建）、重型 + 滾裝運輸群、近岸火力支援群、2 個潛艦群、掃雷群

---

## 基準情境統計結果

```
情境：baseline_2026（200 次蒙地卡羅）
ROC 勝率：62.5% ± 3.4%
PLA 勝率：37.5%
平均持續：18.3 天
```

---

## 免責聲明

本系統為純研究分析工具，所有數值與情境均為學術模型假設，不代表任何實際軍事評估。數值來源：`combat_config.yaml` / `oob_config.yaml` / `scenario.py` / `simulation_engine.py`。

---

## 技術棧

- **後端**：Python 3.11 · FastAPI · Pydantic · DuckDB · PyYAML
- **前端**：React 18 · Vite · Tailwind CSS · Recharts
- **地圖**：GeoJSON（台灣行政區 + 設施圖層）
