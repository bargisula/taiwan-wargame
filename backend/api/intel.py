"""情報知識庫 API：新聞文章 CRUD + Groq RAG 對話。"""
import json
import sqlite3
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.data.database import get_connection
from backend.core.intel_service import analyze_article, chat_with_intel

router = APIRouter(prefix="/api/intel", tags=["intel"])


# ── Pydantic 模型 ─────────────────────────────────────────────────────────────

class ArticleCreate(BaseModel):
    content: str
    source: str = ""
    pub_date: str = ""


class ArticleUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    category: Optional[str] = None
    importance: Optional[int] = None
    tags: Optional[list[str]] = None
    units: Optional[list[str]] = None
    weapons: Optional[list[str]] = None
    bases: Optional[list[str]] = None
    tactics: Optional[list[str]] = None
    source: Optional[str] = None
    pub_date: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    tags: list[str] = []
    units: list[str] = []
    weapons: list[str] = []
    bases: list[str] = []
    tactics: list[str] = []


# ── 工具函式 ──────────────────────────────────────────────────────────────────

def _row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    for field in ("tags", "units", "weapons", "bases", "tactics"):
        try:
            d[field] = json.loads(d.get(field) or "[]")
        except (json.JSONDecodeError, TypeError):
            d[field] = []
    return d


def _search_articles(conn: sqlite3.Connection, **filters) -> list[dict]:
    """彈性篩選：keyword / category / tags / units / weapons / bases / tactics / importance_min"""
    base_sql = "SELECT * FROM news_articles"
    conditions: list[str] = []
    params: list = []

    keyword = filters.get("keyword", "").strip()
    if keyword:
        conditions.append(
            "(title LIKE ? OR summary LIKE ? OR content LIKE ? OR "
            "units LIKE ? OR weapons LIKE ? OR bases LIKE ? OR tactics LIKE ?)"
        )
        kw = f"%{keyword}%"
        params.extend([kw, kw, kw, kw, kw, kw, kw])

    category = filters.get("category", "").strip()
    if category:
        conditions.append("category = ?")
        params.append(category)

    importance_min = filters.get("importance_min")
    if importance_min:
        conditions.append("importance >= ?")
        params.append(int(importance_min))

    date_from = filters.get("date_from", "").strip()
    if date_from:
        conditions.append("(pub_date >= ? OR (pub_date = '' AND created_at >= ?))")
        params.extend([date_from, date_from])

    date_to = filters.get("date_to", "").strip()
    if date_to:
        conditions.append("(pub_date <= ? OR (pub_date = '' AND created_at <= ?))")
        params.extend([date_to, date_to])

    # JSON 陣列欄位：LIKE 模糊比對（SQLite 沒有原生 JSON array contains）
    for field in ("tags", "units", "weapons", "bases", "tactics"):
        values: list[str] = filters.get(field) or []
        for v in values:
            conditions.append(f"{field} LIKE ?")
            params.append(f"%{v}%")

    if conditions:
        base_sql += " WHERE " + " AND ".join(conditions)
    base_sql += " ORDER BY created_at DESC LIMIT 200"

    rows = conn.execute(base_sql, params).fetchall()
    return [_row_to_dict(r) for r in rows]


# ── 路由 ──────────────────────────────────────────────────────────────────────

@router.post("/articles", status_code=201)
def create_article(body: ArticleCreate):
    """貼入文章 → Groq 自動標記 → 儲存。"""
    if not body.content.strip():
        raise HTTPException(400, "content 不能為空")

    # 取得資料庫中已有的自訂分類，讓 LLM 可以引用
    conn = get_connection()
    try:
        rows = conn.execute("SELECT DISTINCT category FROM news_articles WHERE category != ''").fetchall()
        extra_categories = [r["category"] for r in rows]
    finally:
        conn.close()

    tagged = analyze_article(body.content, extra_categories=extra_categories)

    conn = get_connection()
    try:
        cur = conn.execute(
            """INSERT INTO news_articles
               (content, source, pub_date, title, summary, category, importance,
                tags, units, weapons, bases, tactics)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                body.content, body.source, body.pub_date,
                tagged["title"], tagged["summary"], tagged["category"],
                tagged["importance"], tagged["tags"], tagged["units"],
                tagged["weapons"], tagged["bases"], tagged["tactics"],
            ),
        )
        conn.commit()
        article_id = cur.lastrowid
        row = conn.execute("SELECT * FROM news_articles WHERE id=?", (article_id,)).fetchone()
        return _row_to_dict(row)
    finally:
        conn.close()


@router.get("/articles")
def list_articles(
    keyword: str = "",
    category: str = "",
    importance_min: int = 0,
    date_from: str = "",
    date_to: str = "",
    tags: str = "",
    units: str = "",
    weapons: str = "",
    bases: str = "",
    tactics: str = "",
):
    """列出文章，支援多維篩選（陣列欄位以逗號分隔傳入）。"""
    def _split(v: str) -> list[str]:
        return [x.strip() for x in v.split(",") if x.strip()] if v else []

    conn = get_connection()
    try:
        articles = _search_articles(
            conn,
            keyword=keyword,
            category=category,
            importance_min=importance_min if importance_min > 0 else None,
            date_from=date_from,
            date_to=date_to,
            tags=_split(tags),
            units=_split(units),
            weapons=_split(weapons),
            bases=_split(bases),
            tactics=_split(tactics),
        )
        return articles
    finally:
        conn.close()


@router.get("/articles/{article_id}")
def get_article(article_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM news_articles WHERE id=?", (article_id,)).fetchone()
        if not row:
            raise HTTPException(404, "找不到文章")
        return _row_to_dict(row)
    finally:
        conn.close()


@router.patch("/articles/{article_id}")
def update_article(article_id: int, body: ArticleUpdate):
    """手動編輯標籤、摘要等欄位。"""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM news_articles WHERE id=?", (article_id,)).fetchone()
        if not row:
            raise HTTPException(404, "找不到文章")

        updates: dict[str, object] = {}
        for field in ("title", "summary", "category", "importance", "source", "pub_date"):
            val = getattr(body, field)
            if val is not None:
                updates[field] = val
        for field in ("tags", "units", "weapons", "bases", "tactics"):
            val = getattr(body, field)
            if val is not None:
                updates[field] = json.dumps(val, ensure_ascii=False)

        if not updates:
            return _row_to_dict(row)

        set_clause = ", ".join(f"{k}=?" for k in updates)
        params = list(updates.values()) + [article_id]
        conn.execute(f"UPDATE news_articles SET {set_clause} WHERE id=?", params)
        conn.commit()
        row = conn.execute("SELECT * FROM news_articles WHERE id=?", (article_id,)).fetchone()
        return _row_to_dict(row)
    finally:
        conn.close()


@router.delete("/articles/{article_id}", status_code=204)
def delete_article(article_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM news_articles WHERE id=?", (article_id,))
        conn.commit()
    finally:
        conn.close()


@router.get("/meta/facets")
def get_facets():
    """回傳所有出現過的 tags / units / weapons / bases / tactics，供前端篩選器使用。"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT tags, units, weapons, bases, tactics, category FROM news_articles"
        ).fetchall()
    finally:
        conn.close()

    facets: dict[str, set] = {
        "tags": set(), "units": set(), "weapons": set(),
        "bases": set(), "tactics": set(), "categories": set(),
    }
    for row in rows:
        for field in ("tags", "units", "weapons", "bases", "tactics"):
            try:
                for item in json.loads(row[field] or "[]"):
                    if item:
                        facets[field].add(item)
            except Exception:
                pass
        if row["category"]:
            facets["categories"].add(row["category"])

    return {k: sorted(v) for k, v in facets.items()}


@router.post("/chat")
def chat(body: ChatRequest):
    """RAG 對話：取全部文章送 Groq，讓 LLM 自行判斷相關性。"""
    if not body.question.strip():
        raise HTTPException(400, "question 不能為空")

    conn = get_connection()
    try:
        # 有篩選條件時先過濾，否則拉全部（個人知識庫筆數有限，交給 Groq 判斷相關性）
        has_filter = any([body.tags, body.units, body.weapons, body.bases, body.tactics])
        if has_filter:
            articles = _search_articles(
                conn,
                tags=body.tags,
                units=body.units,
                weapons=body.weapons,
                bases=body.bases,
                tactics=body.tactics,
            )
        else:
            rows = conn.execute(
                "SELECT * FROM news_articles ORDER BY importance DESC, created_at DESC LIMIT 50"
            ).fetchall()
            articles = [_row_to_dict(r) for r in rows]
    finally:
        conn.close()

    answer = chat_with_intel(body.question, articles)
    return {
        "answer": answer,
        "sources": [{"id": a["id"], "title": a["title"]} for a in articles[:8]],
    }
