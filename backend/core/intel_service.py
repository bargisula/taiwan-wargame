"""情報知識庫服務：Groq 自動標記 + RAG 對話。"""
import json
import os
from pathlib import Path

from groq import Groq

# 載入根目錄 .env
_env_path = Path(__file__).resolve().parents[2] / ".env"
if _env_path.exists():
    for line in _env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

_client: Groq | None = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=os.environ["GROQ_API_KEY"])
    return _client


# ── 預設軍事標籤清單（供 LLM 參考） ──────────────────────────────────────────
PREDEFINED_TAGS = [
    # 態勢類
    "武力展示", "戰略威懾", "台海緊張", "灰色地帶", "封鎖行動",
    # 武力類型
    "飛彈試射", "兩棲作戰", "空中力量", "海上力量", "陸軍部署",
    "電子戰", "網路作戰", "太空作戰", "無人機作戰", "後勤補給",
    # 政治外交
    "外交政治", "經濟制裁", "美台關係", "中美關係", "日台關係",
    "軍售", "武器採購", "演習訓練",
    # 戰術
    "精準打擊", "飽和攻擊", "斬首行動", "電磁壓制", "反艦作戰",
    "防空壓制", "心理戰", "資訊戰",
]

PREDEFINED_TACTICS = [
    "精準打擊", "飽和攻擊", "兩棲登陸", "斬首行動", "電磁壓制",
    "反艦作戰", "防空壓制", "封鎖作戰", "心理戰", "資訊戰",
    "電子欺騙", "水下作戰", "無人機蜂群", "空降作戰", "縱深打擊",
]

# ── 自動標記 ─────────────────────────────────────────────────────────────────

_TAG_SYSTEM = """你是一位專精台海軍事情勢的情報分析師。
收到一段新聞或情報文字後，請嚴格以 JSON 回傳下列欄位，不要輸出任何其他文字：

{
  "title": "15字內的標題",
  "summary": "2-3句重點摘要（繁體中文）",
  "category": "下列其一：武力展示|飛彈試射|兩棲作戰|空中力量|海上力量|陸軍部署|電子戰|網路作戰|外交政治|經濟制裁|演習訓練|武器採購|後勤補給|其他",
  "importance": 1到5的整數（5=極高重要性），
  "tags": ["從預定清單選最多6個相關標籤"],
  "units": ["文中提到的部隊番號或名稱，如：東部戰區、79集團軍、054A型護衛艦"],
  "weapons": ["文中提到的武器裝備，如：DF-17、J-20、055型驅逐艦"],
  "bases": ["文中提到的駐地或戰略地點，如：福州、廈門、南海、台灣海峽中線"],
  "tactics": ["文中涉及的攻擊戰術或作戰概念，如：飽和攻擊、兩棲登陸、電磁壓制"]
}

預定標籤清單供參考：""" + "、".join(PREDEFINED_TAGS)


def analyze_article(content: str, extra_categories: list[str] | None = None) -> dict:
    """呼叫 Groq 對文章自動標記，回傳結構化欄位。
    extra_categories: 資料庫中已有的自訂分類，動態加入 prompt 供 LLM 參考。
    """
    client = _get_client()
    system_prompt = _TAG_SYSTEM
    if extra_categories:
        custom = [c for c in extra_categories if c not in (
            "武力展示", "飛彈試射", "兩棲作戰", "空中力量", "海上力量",
            "陸軍部署", "電子戰", "網路作戰", "外交政治", "經濟制裁",
            "演習訓練", "武器採購", "後勤補給", "其他"
        )]
        if custom:
            system_prompt += "\n\n使用者已建立的自訂分類（可優先採用）：" + "、".join(custom)
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content[:4000]},
        ],
        temperature=0.1,
        max_tokens=1024,
    )
    raw = resp.choices[0].message.content.strip()
    # 去掉可能的 markdown code fence
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {}

    return {
        "title": str(data.get("title", ""))[:100],
        "summary": str(data.get("summary", "")),
        "category": str(data.get("category", "其他")),
        "importance": int(data.get("importance", 3)),
        "tags": json.dumps(data.get("tags", []), ensure_ascii=False),
        "units": json.dumps(data.get("units", []), ensure_ascii=False),
        "weapons": json.dumps(data.get("weapons", []), ensure_ascii=False),
        "bases": json.dumps(data.get("bases", []), ensure_ascii=False),
        "tactics": json.dumps(data.get("tactics", []), ensure_ascii=False),
    }


# ── RAG 對話 ──────────────────────────────────────────────────────────────────

_CHAT_SYSTEM = """你是一位台海軍事情勢分析師，依據提供的情報文章回答問題。
回答請簡潔、直接、使用繁體中文。
若情報不足請明確說明，不要捏造資訊。
引用資訊時請標注來源文章編號（如：[文章#3]）。"""


def chat_with_intel(question: str, articles: list[dict]) -> str:
    """以 RAG 方式：將相關文章作為 context，呼叫 Groq 回答問題。"""
    client = _get_client()

    if not articles:
        context = "（目前知識庫無相關情報）"
    else:
        parts = []
        for a in articles[:8]:
            parts.append(
                f"[文章#{a['id']}] {a['title']} ({a['pub_date'] or a['created_at'][:10]})\n"
                f"分類：{a['category']} | 重要性：{'★' * a['importance']}\n"
                f"摘要：{a['summary']}\n"
                f"部隊：{a['units']} | 武器：{a['weapons']} | 駐地：{a['bases']}\n"
                f"戰術：{a['tactics']}\n"
                f"原文節錄：{a['content'][:500]}"
            )
        context = "\n\n---\n\n".join(parts)

    user_msg = f"以下是相關情報文章：\n\n{context}\n\n問題：{question}"

    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": _CHAT_SYSTEM},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.3,
        max_tokens=1024,
    )
    return resp.choices[0].message.content.strip()
