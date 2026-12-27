import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path
from typing import List, Dict, Any

from app.config import settings


def embed_text_chinese(text: str, dim: int = 384) -> List[float]:
    """
    100% 本地离线中文向量化（字符 uni/bi-gram 特征哈希 + L2 归一化，384 维），
    不依赖外部 ONNX 下载，兼容中文路径与离线私有化环境。
    """
    vec = [0.0] * dim
    clean = re.sub(r"\s+", "", text)
    tokens = list(clean) + [clean[i : i + 2] for i in range(max(0, len(clean) - 1))]
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _cosine_sim(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def split_legal_markdown(text: str, source: str, category: str) -> List[Dict[str, Any]]:
    """
    面向法律长文本的结构化切分：
    优先按【第X条】或二级标题切分，保留法条编号与层级元数据。
    """
    chunks = []
    pattern = re.compile(r"(?=^(?:#{1,3}\s+|【第[一二三四五六七八九十百千0-9]+条】))", re.MULTILINE)
    parts = [p.strip() for p in pattern.split(text) if p.strip()]

    for idx, part in enumerate(parts):
        if len(part) < 15:
            continue
        article_match = re.search(r"【?(第[一二三四五六七八九十百千0-9]+条)】?", part[:80])
        article_no = article_match.group(1) if article_match else f"片段-{idx+1}"
        if len(part) <= 900:
            chunks.append({
                "id": f"{source}::{idx}",
                "text": part,
                "metadata": {"source": source, "category": category, "article_no": article_no},
            })
        else:
            for sub_i in range(0, len(part), 750):
                sub = part[sub_i : sub_i + 850]
                chunks.append({
                    "id": f"{source}::{idx}_{sub_i}",
                    "text": sub,
                    "metadata": {"source": source, "category": category, "article_no": article_no},
                })
    return chunks


class _CollectionCompat:
    """Compatibility wrapper exposing .count() for health/admin endpoints."""

    def __init__(self, kb: "LegalKnowledgeBase"):
        self._kb = kb

    def count(self) -> int:
        return self._kb.count()


class LegalKnowledgeBase:
    """本地法律知识库（持久化向量存储 + 关键词/向量混合召回）"""

    def __init__(self):
        settings.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self.db_path = settings.CHROMA_DIR / "legal_vectors.sqlite"
        self._init_db()
        self.collection = _CollectionCompat(self)

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path), check_same_thread=False)

    def _init_db(self):
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS kb_chunks (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL,
                    category TEXT NOT NULL,
                    article_no TEXT NOT NULL,
                    embedding TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def count(self) -> int:
        with self._conn() as conn:
            row = conn.execute("SELECT COUNT(*) FROM kb_chunks").fetchone()
            return int(row[0]) if row else 0

    def ingest_from_kb_dir(self, kb_dir: Path = settings.KB_DIR) -> Dict[str, int]:
        rows = []
        doc_files = 0

        for cat in ("laws", "documents", "contracts"):
            cat_dir = kb_dir / cat
            if not cat_dir.exists():
                continue
            for md_file in sorted(cat_dir.glob("*.md")):
                doc_files += 1
                text = md_file.read_text(encoding="utf-8")
                for c in split_legal_markdown(text, md_file.stem, cat):
                    vec = embed_text_chinese(c["text"])
                    rows.append((
                        c["id"],
                        c["text"],
                        c["metadata"]["source"],
                        c["metadata"]["category"],
                        c["metadata"]["article_no"],
                        json.dumps(vec),
                    ))

        cases_dir = kb_dir / "cases"
        if cases_dir.exists():
            for jf in sorted(cases_dir.glob("*.json")):
                doc_files += 1
                data = json.loads(jf.read_text(encoding="utf-8"))
                for case in data.get("cases", []):
                    cid = case.get("case_id", jf.stem)
                    text = (
                        f"【典型案例】{case.get('title', '')}\n"
                        f"领域：{case.get('domain', '')}\n"
                        f"案情：{case.get('facts', '')}\n"
                        f"争议焦点：{case.get('dispute_focus', '')}\n"
                        f"裁判要旨：{case.get('holding', '')}\n"
                        f"适用法条：{', '.join(case.get('legal_basis', []))}"
                    )
                    vec = embed_text_chinese(text)
                    rows.append((
                        f"case::{cid}",
                        text,
                        case.get("title", cid),
                        "cases",
                        cid,
                        json.dumps(vec),
                    ))

        if rows:
            with self._conn() as conn:
                conn.executemany(
                    """
                    INSERT INTO kb_chunks (id, content, source, category, article_no, embedding)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        content=excluded.content,
                        source=excluded.source,
                        category=excluded.category,
                        article_no=excluded.article_no,
                        embedding=excluded.embedding
                    """,
                    rows,
                )
                conn.commit()
        return {"doc_files": doc_files, "chunks": len(rows)}

    def search(self, query: str, category: str | None = None, top_k: int = 5,
               query_vector: List[float] | None = None) -> List[Dict[str, Any]]:
        if self.count() == 0:
            self.ingest_from_kb_dir()

        q_vec = query_vector if query_vector is not None else embed_text_chinese(query)
        keywords = [w for w in re.split(r"[\s，。？！、；：]+", query) if len(w) >= 2]

        with self._conn() as conn:
            if category:
                cur = conn.execute(
                    "SELECT content, source, category, article_no, embedding FROM kb_chunks WHERE category=?",
                    (category,),
                )
            else:
                cur = conn.execute(
                    "SELECT content, source, category, article_no, embedding FROM kb_chunks"
                )
            all_rows = cur.fetchall()

        results = []
        for content, source, cat, article_no, emb_json in all_rows:
            vec = json.loads(emb_json)
            sim = _cosine_sim(q_vec, vec)
            kw_hits = sum(1 for kw in keywords if kw in content)
            score = sim + 0.08 * kw_hits
            results.append({
                "content": content,
                "source": source,
                "category": cat,
                "article_no": article_no,
                "score": round(score, 4),
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]


kb_instance = LegalKnowledgeBase()
