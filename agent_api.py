# -*- coding: utf-8 -*-
"""Agent 调用接口：只读查询攻略知识库，统一输出 JSON。

用法：
    python agent_api.py stats
    python agent_api.py search "月城柳 配队" --limit 5
    python agent_api.py get doc 71061365
    python agent_api.py get video BV1r5q9YXECT
    python agent_api.py list docs --limit 10
所有命令都返回 JSON（stdout），可直接被 Agent / 程序解析。
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "kb" / "videos.db"
MD = ROOT / "kb" / "md"
IMG = ROOT / "kb" / "images"


def conn() -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=15)
    c.row_factory = sqlite3.Row
    return c


def _rel(p: str) -> str:
    """把绝对路径转成包内相对路径，方便复制到别的机器。"""
    try:
        return str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    except Exception:                          # noqa: BLE001
        pass
    parts = re.split(r"[\\/]+", str(p or ""))
    for i, seg in enumerate(parts):
        if seg == "kb" and i + 1 < len(parts):
            return "/".join(parts[i:])
    return p


def _terms(q: str) -> list[str]:
    return [t for t in re.split(r"\s+", (q or "").strip()) if t]


def _where_all(cols: tuple[str, ...], terms: list[str]) -> tuple[str, list[str]]:
    clauses, params = [], []
    for t in terms:
        like = f"%{t}%"
        clauses.append("(" + " OR ".join(f"{c} LIKE ?" for c in cols) + ")")
        params.extend([like] * len(cols))
    return " AND ".join(clauses), params


def _snippet(text: str, q: str, width: int = 160) -> str:
    text = text or ""
    hits = [text.find(t) for t in _terms(q) if text.find(t) >= 0]
    i = min(hits) if hits else -1
    if i < 0:
        return text[:width]
    start = max(0, i - width // 3)
    return ("…" if start else "") + text[start:start + width]


def do_search(q: str, limit: int, kind: str) -> dict:
    terms = _terms(q)
    if not terms:
        return {"query": q, "count": 0, "results": []}
    c = conn()
    out = []
    if kind in ("all", "doc"):
        where, params = _where_all(("title", "summary", "body"), terms)
        rank = " + ".join("CASE WHEN title LIKE ? THEN 1 ELSE 0 END" for _ in terms)
        for r in c.execute(f"SELECT source, source_id, title, url, summary, md_path FROM documents "
                           f"WHERE {where} ORDER BY ({rank}) DESC, id DESC LIMIT ?",
                           (*params, *[f"%{t}%" for t in terms], limit)):
            out.append({"kind": "doc", "id": r["source_id"], "source": r["source"],
                        "title": r["title"], "url": r["url"],
                        "snippet": _snippet(r["summary"] or "", q), "path": _rel(r["md_path"])})
    if kind in ("all", "video"):
        clauses, params = [], []
        for t in terms:
            like = f"%{t}%"
            clauses.append(
                "(v.title LIKE ? OR v.summary LIKE ? OR "
                "EXISTS (SELECT 1 FROM knowledge k WHERE k.video_id=v.id AND (k.name LIKE ? OR k.detail LIKE ?)) OR "
                "EXISTS (SELECT 1 FROM segments s WHERE s.video_id=v.id AND s.text LIKE ?))"
            )
            params.extend([like] * 5)
        where = " AND ".join(clauses)
        rank = " + ".join("CASE WHEN v.title LIKE ? THEN 2 WHEN v.summary LIKE ? THEN 1 ELSE 0 END" for _ in terms)
        rank_params = [f"%{t}%" for t in terms for _ in (0, 1)]
        for r in c.execute(f"SELECT v.id, v.title, v.url, v.summary, v.md_path FROM videos v "
                           f"WHERE {where} ORDER BY ({rank}) DESC, v.created_at DESC LIMIT ?",
                           (*params, *rank_params, limit)):
            out.append({"kind": "video", "id": r["id"], "title": r["title"], "url": r["url"],
                        "snippet": _snippet(r["summary"] or "", q), "path": _rel(r["md_path"])})
    if kind in ("all", "segment"):
        where, params = _where_all(("v.title", "s.text"), terms)
        for r in c.execute(f"SELECT v.id, v.title, s.start, s.text FROM segments s "
                           f"JOIN videos v ON v.id=s.video_id WHERE {where} LIMIT ?", (*params, limit)):
            out.append({"kind": "segment", "id": r["id"], "title": r["title"],
                        "t": int(r["start"]), "snippet": _snippet(r["text"], q), "path": ""})
    if kind in ("all", "image"):
        where, params = _where_all(("d.title", "i.description"), terms)
        for r in c.execute(f"SELECT d.title, i.source_id, i.idx, i.description, i.local_path FROM images i "
                           f"JOIN documents d ON d.source=i.source AND d.source_id=i.source_id "
                           f"WHERE {where} LIMIT ?", (*params, limit)):
            out.append({"kind": "image", "id": f"{r['source_id']}#{r['idx']}", "title": r["title"],
                        "snippet": _snippet(r["description"], q), "path": _rel(r["local_path"])})
    results = out[:limit]
    return {"query": q, "count": len(results), "results": results}


def do_get(kind: str, ident: str) -> dict:
    c = conn()
    if kind == "doc":
        r = c.execute("SELECT * FROM documents WHERE source_id=? ORDER BY id DESC LIMIT 1", (ident,)).fetchone()
        if not r:
            return {"error": f"doc {ident} 不存在"}
        meta = {}
        try:
            meta = json.loads(r["meta"] or "{}")
        except Exception:                      # noqa: BLE001
            pass
        imgs = [{"idx": x["idx"], "url": x["url"], "desc": x["description"],
                 "path": _rel(x["local_path"])}
                for x in c.execute("SELECT idx,url,local_path,description FROM images "
                                   "WHERE source=? AND source_id=? ORDER BY idx", (r["source"], ident))]
        return {"kind": "doc", "id": ident, "source": r["source"], "title": r["title"],
                "url": r["url"], "author": r["author"], "published": r["published"],
                "version": r["version_tag"], "summary": r["summary"], "meta": meta,
                "body": r["body"], "images": imgs, "path": _rel(r["md_path"])}
    if kind == "video":
        r = c.execute("SELECT * FROM videos WHERE id=?", (ident,)).fetchone()
        if not r:
            return {"error": f"video {ident} 不存在"}
        jp = Path(r["md_path"]).with_suffix(".json") if r["md_path"] else None
        data = {}
        try:
            data = json.loads(Path(jp).read_text(encoding="utf-8")) if jp else {}
        except Exception:                      # noqa: BLE001
            pass
        segs = data.get("subtitles") or data.get("segments") or []
        return {"kind": "video", "id": ident, "title": r["title"], "url": r["url"],
                "uploader": r["uploader"], "duration": r["duration"], "published": r["published"],
                "summary": data.get("summary") or {}, "transcript": segs,
                "frame_notes": data.get("frames") or [], "path": _rel(r["md_path"])}
    return {"error": f"不支持的 kind：{kind}"}


def do_list(kind: str, limit: int) -> dict:
    c = conn()
    items = []
    if kind == "docs":
        for r in c.execute("SELECT source, source_id, title, url, published, md_path FROM documents "
                           "ORDER BY id DESC LIMIT ?", (limit,)):
            items.append({"kind": "doc", "id": r["source_id"], "source": r["source"],
                          "title": r["title"], "url": r["url"],
                          "published": r["published"], "path": _rel(r["md_path"])})
    elif kind == "videos":
        for r in c.execute("SELECT id, title, url, uploader, duration, published, md_path "
                           "FROM videos ORDER BY created_at DESC LIMIT ?", (limit,)):
            items.append({"kind": "video", "id": r["id"], "title": r["title"], "url": r["url"],
                          "uploader": r["uploader"], "duration": r["duration"],
                          "published": r["published"], "path": _rel(r["md_path"])})
    else:
        return {"error": f"不支持的 list kind：{kind}（docs/videos）"}
    return {"kind": kind, "count": len(items), "items": items}


def do_stats() -> dict:
    c = conn()
    one = lambda sql: c.execute(sql).fetchone()[0]  # noqa: E731
    return {"videos": one("SELECT COUNT(*) FROM videos"),
            "documents": one("SELECT COUNT(*) FROM documents"),
            "images": one("SELECT COUNT(*) FROM images"),
            "segments": one("SELECT COUNT(*) FROM segments"),
            "uploaders": [r[0] for r in c.execute(
                "SELECT DISTINCT uploader FROM videos WHERE uploader<>''")]}


def main() -> int:
    p = argparse.ArgumentParser(description="攻略知识库 Agent 只读接口（JSON 输出）")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("query")
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--kind", default="all", choices=("all", "doc", "video", "segment", "image"))
    g = sub.add_parser("get"); g.add_argument("kind", choices=("doc", "video")); g.add_argument("id")
    li = sub.add_parser("list"); li.add_argument("kind", choices=("docs", "videos"))
    li.add_argument("--limit", type=int, default=20)
    sub.add_parser("stats")
    args = p.parse_args()

    if args.cmd == "search":
        data = do_search(args.query, args.limit, args.kind)
    elif args.cmd == "get":
        data = do_get(args.kind, args.id)
    elif args.cmd == "list":
        data = do_list(args.kind, args.limit)
    else:
        data = do_stats()
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
