"""SQLite 持久化：调用历史与评测结果。"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def _get_conn() -> sqlite3.Connection:
    global _conn
    from .config import get_settings
    if _conn is None:
        path: Path = get_settings().db_path
        path.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(str(path), check_same_thread=False)
        _conn.execute("""CREATE TABLE IF NOT EXISTS history(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, task TEXT,
            language TEXT, input TEXT, output TEXT, meta TEXT)""")
        _conn.commit()
    return _conn


def add_history(task: str, language: str, input_: str, output: str,
                meta: dict | None = None) -> int:
    with _lock:
        cur = _get_conn().execute(
            "INSERT INTO history(ts,task,language,input,output,meta) VALUES(?,?,?,?,?,?)",
            (time.time(), task, language, input_[:8000], output[:20000],
             json.dumps(meta or {}, ensure_ascii=False)))
        _get_conn().commit()
        return cur.lastrowid


def list_history(limit: int = 50) -> list[dict]:
    with _lock:
        rows = _get_conn().execute(
            "SELECT id,ts,task,language,input,output,meta FROM history "
            "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{"id": r[0], "ts": r[1], "task": r[2], "language": r[3],
             "input": r[4][:400], "output": r[5][:2000], "meta": r[6]} for r in rows]
