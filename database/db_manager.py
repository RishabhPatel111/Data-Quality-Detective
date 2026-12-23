from pathlib import Path
import json
import sqlite3
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "data_quality.db"


def _connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                analysed_at TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                column_count INTEGER NOT NULL,
                score INTEGER NOT NULL,
                result_json TEXT NOT NULL
            )
        """)


def save_analysis(filename, row_count, column_count, score, result):
    with _connect() as conn:
        cursor = conn.execute(
            "INSERT INTO analyses (filename, analysed_at, row_count, column_count, score, result_json) VALUES (?, ?, ?, ?, ?, ?)",
            (filename, datetime.now().astimezone().isoformat(timespec="seconds"),
             row_count, column_count, score, json.dumps(result, ensure_ascii=False))
        )
        return int(cursor.lastrowid)


def get_history(limit=30):
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, filename, analysed_at, row_count, column_count, score FROM analyses ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()
        return [dict(row) for row in rows]


def get_analysis(analysis_id):
    with _connect() as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
        if not row:
            return None
        result = dict(row)
        result["result"] = json.loads(result.pop("result_json"))
        return result
