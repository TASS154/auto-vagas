import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

from app.config import DB_PATH, ROOT

SEARCH_FIELDS = {"status", "message", "sources_json", "finished_at"}
JOB_FIELDS = {"cover_letter", "status", "score", "reasons_json", "gaps_json"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _database_url() -> str:
    return os.getenv("DATABASE_URL", "").strip()


def _published() -> bool:
    return bool(os.getenv("CURSOR_APP_ID", "").strip())


def using_postgres() -> bool:
    return bool(_database_url())


def _ensure_database() -> None:
    if using_postgres():
        return
    if _published():
        raise RuntimeError("DATABASE_URL is not set: declare the database in cursor-app.json and publish again")


@contextmanager
def connect():
    _ensure_database()
    if using_postgres():
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(_database_url(), row_factory=dict_row)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _sql(query: str) -> str:
    if using_postgres():
        return query.replace("?", "%s")
    return query


def _row(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def ensure_ready() -> None:
    init_db()


def init_db() -> None:
    _ensure_database()
    if using_postgres():
        with connect() as conn:
            for name in ("001_init.sql", "002_owner.sql", "003_sessions.sql"):
                migration = (ROOT / "migrations" / name).read_text(encoding="utf-8")
                for statement in (part.strip() for part in migration.split(";") if part.strip()):
                    conn.execute(statement)
        return

    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                filename TEXT,
                resume_text TEXT,
                profile_json TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                status TEXT NOT NULL,
                message TEXT,
                sources_json TEXT,
                created_at TEXT,
                finished_at TEXT
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                search_id INTEGER,
                source TEXT NOT NULL,
                source_id TEXT NOT NULL,
                title TEXT NOT NULL,
                company TEXT,
                location TEXT,
                workplace TEXT,
                salary TEXT,
                url TEXT NOT NULL,
                description TEXT,
                score INTEGER,
                reasons_json TEXT,
                gaps_json TEXT,
                status TEXT NOT NULL DEFAULT 'nova',
                cover_letter TEXT,
                created_at TEXT,
                UNIQUE(source, source_id)
            );

            CREATE TABLE IF NOT EXISTS preferences (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                prefs_json TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS owner (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                owner_sub TEXT NOT NULL,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        _ensure_job_columns(conn)


def _ensure_job_columns(conn: sqlite3.Connection) -> None:
    existing = {row[1] for row in conn.execute("PRAGMA table_info(jobs)")}
    columns = {
        "schedule_start": "TEXT",
        "schedule_end": "TEXT",
        "hours_per_day": "REAL",
        "contract": "TEXT",
        "seniority": "TEXT",
    }
    for name, kind in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE jobs ADD COLUMN {name} {kind}")


def save_session(token_hash: str, expires_at: str) -> None:
    now = _now()
    with connect() as conn:
        conn.execute(_sql("DELETE FROM sessions WHERE expires_at < ?"), (now,))
        conn.execute(
            _sql("INSERT INTO sessions (token_hash, expires_at, created_at) VALUES (?, ?, ?)"),
            (token_hash, expires_at, now),
        )


def session_exists(token_hash: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            _sql("SELECT token_hash FROM sessions WHERE token_hash = ? AND expires_at >= ?"),
            (token_hash, _now()),
        ).fetchone()
    return row is not None


def delete_session(token_hash: str) -> None:
    with connect() as conn:
        conn.execute(_sql("DELETE FROM sessions WHERE token_hash = ?"), (token_hash,))


def claim_owner(owner_sub: str) -> bool:
    with connect() as conn:
        row = conn.execute("SELECT owner_sub FROM owner WHERE id = 1").fetchone()
        current = _row(row)
        if current:
            return current["owner_sub"] == owner_sub
        conn.execute(
            _sql("INSERT INTO owner (id, owner_sub, updated_at) VALUES (1, ?, ?)"),
            (owner_sub, _now()),
        )
        return True


def save_preferences(prefs: dict[str, Any]) -> None:
    with connect() as conn:
        conn.execute(
            _sql(
                """
                INSERT INTO preferences (id, prefs_json, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    prefs_json = excluded.prefs_json,
                    updated_at = excluded.updated_at
                """
            ),
            (json.dumps(prefs, ensure_ascii=False), _now()),
        )


def get_preferences() -> dict[str, Any]:
    with connect() as conn:
        row = conn.execute("SELECT prefs_json FROM preferences WHERE id = 1").fetchone()
    data = _row(row)
    if not data:
        return {}
    return json.loads(data["prefs_json"] or "{}")


def save_profile(filename: str, resume_text: str, profile: dict[str, Any] | None = None) -> None:
    with connect() as conn:
        conn.execute(
            _sql(
                """
                INSERT INTO profile (id, filename, resume_text, profile_json, updated_at)
                VALUES (1, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    filename = excluded.filename,
                    resume_text = excluded.resume_text,
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at
                """
            ),
            (filename, resume_text, json.dumps(profile or {}, ensure_ascii=False), _now()),
        )


def get_profile() -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    data = _row(row)
    if not data:
        return None
    data["profile"] = json.loads(data.pop("profile_json") or "{}")
    return data


def create_search() -> int:
    with connect() as conn:
        if using_postgres():
            row = conn.execute(
                _sql(
                    "INSERT INTO searches (status, message, sources_json, created_at) VALUES (?, ?, ?, ?) RETURNING id"
                ),
                ("rodando", "Iniciando busca", "{}", _now()),
            ).fetchone()
            return int(row["id"])
        cur = conn.execute(
            "INSERT INTO searches (status, message, sources_json, created_at) VALUES (?, ?, ?, ?)",
            ("rodando", "Iniciando busca", "{}", _now()),
        )
        return int(cur.lastrowid)


def update_search(search_id: int, **fields: Any) -> None:
    fields = {key: value for key, value in fields.items() if key in SEARCH_FIELDS}
    if not fields:
        return
    columns = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [search_id]
    with connect() as conn:
        conn.execute(_sql(f"UPDATE searches SET {columns} WHERE id = ?"), values)


def latest_search() -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM searches ORDER BY id DESC LIMIT 1").fetchone()
    data = _row(row)
    if not data:
        return None
    data["sources"] = json.loads(data.pop("sources_json") or "{}")
    return data


def upsert_jobs(search_id: int, jobs: list[dict[str, Any]]) -> None:
    with connect() as conn:
        for job in jobs:
            conn.execute(
                _sql(
                    """
                    INSERT INTO jobs (
                        search_id, source, source_id, title, company, location, workplace,
                        salary, url, description, score, reasons_json, gaps_json, status, created_at,
                        schedule_start, schedule_end, hours_per_day, contract, seniority
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'nova', ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source, source_id) DO UPDATE SET
                        search_id = excluded.search_id,
                        title = excluded.title,
                        company = excluded.company,
                        location = excluded.location,
                        workplace = excluded.workplace,
                        salary = excluded.salary,
                        url = excluded.url,
                        description = excluded.description,
                        score = excluded.score,
                        reasons_json = excluded.reasons_json,
                        gaps_json = excluded.gaps_json,
                        schedule_start = excluded.schedule_start,
                        schedule_end = excluded.schedule_end,
                        hours_per_day = excluded.hours_per_day,
                        contract = excluded.contract,
                        seniority = excluded.seniority
                    """
                ),
                (
                    search_id,
                    job["source"],
                    job["source_id"],
                    job["title"],
                    job.get("company"),
                    job.get("location"),
                    job.get("workplace"),
                    job.get("salary"),
                    job["url"],
                    job.get("description") or "",
                    job.get("score"),
                    json.dumps(job.get("reasons") or [], ensure_ascii=False),
                    json.dumps(job.get("gaps") or [], ensure_ascii=False),
                    _now(),
                    job.get("schedule_start") or "",
                    job.get("schedule_end") or "",
                    job.get("hours_per_day"),
                    job.get("contract") or "",
                    job.get("seniority") or "",
                ),
            )


def list_jobs(status: str | None = None) -> list[dict[str, Any]]:
    latest = latest_search()
    clauses = []
    params: list[Any] = []
    if latest:
        clauses.append("search_id = ?")
        params.append(latest["id"])
    if status:
        clauses.append("status = ?")
        params.append(status)
    query = "SELECT * FROM jobs"
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY COALESCE(score, 0) DESC, id DESC"
    with connect() as conn:
        rows = conn.execute(_sql(query), params).fetchall()
    jobs = []
    for row in rows:
        item = dict(row)
        item["reasons"] = json.loads(item.pop("reasons_json") or "[]")
        item["gaps"] = json.loads(item.pop("gaps_json") or "[]")
        jobs.append(item)
    return jobs


def get_job(job_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(_sql("SELECT * FROM jobs WHERE id = ?"), (job_id,)).fetchone()
    item = _row(row)
    if not item:
        return None
    item["reasons"] = json.loads(item.pop("reasons_json") or "[]")
    item["gaps"] = json.loads(item.pop("gaps_json") or "[]")
    return item


def update_job(job_id: int, **fields: Any) -> None:
    fields = {key: value for key, value in fields.items() if key in JOB_FIELDS}
    if not fields:
        return
    columns = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [job_id]
    with connect() as conn:
        conn.execute(_sql(f"UPDATE jobs SET {columns} WHERE id = ?"), values)
