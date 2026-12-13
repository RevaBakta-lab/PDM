"""SQLite database layer for Agenda Publikasi & Dokumentasi."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DB_PATH = Path(
    os.environ.get("DATABASE_PATH", str(Path(__file__).resolve().parent / "agenda.db"))
)

RAW_HOLIDAYS = """2026-12-22 Hari Ibu|p
2026-12-25 Hari Raya Natal|r
2027-01-01 Tahun Baru Masehi|r
2027-01-05 Isra Mikraj|r
2027-01-13 Hari Raya Galungan|r
2027-01-23 Hari Raya Kuningan|r
2027-02-06 Tahun Baru Imlek|r
2027-02-09 Hari Pers Nasional|p
2027-03-08 Hari Raya Nyepi|r
2027-03-08 Hari Perempuan Internasional|p
2027-03-10 Hari Raya Idulfitri|r
2027-03-26 Wafat Yesus Kristus|r
2027-03-28 Hari Raya Paskah|r
2027-04-21 Hari Kartini|p
2027-04-22 Hari Bumi|p
2027-05-01 Hari Buruh Internasional|p
2027-05-02 Hari Pendidikan Nasional|p
2027-05-06 Kenaikan Yesus Kristus|r
2027-05-17 Hari Raya Iduladha|r
2027-05-20 Hari Raya Waisak|r
2027-05-20 Hari Kebangkitan Nasional|p
2027-05-29 Hari Raya Saraswati|r
2027-06-01 Hari Lahir Pancasila|p
2027-06-05 Hari Lingkungan Hidup Sedunia|p
2027-06-06 Tahun Baru Islam|r
2027-07-23 Hari Anak Nasional|p
2027-08-11 Hari Raya Galungan|r
2027-08-15 Maulid Nabi Muhammad SAW|r
2027-08-17 Hari Kemerdekaan Republik Indonesia|p
2027-08-21 Hari Raya Kuningan|r
2027-10-02 Hari Batik Nasional|p
2027-10-28 Hari Sumpah Pemuda|p
2027-11-10 Hari Pahlawan|p
2027-11-25 Hari Guru Nasional|p
2027-12-22 Hari Ibu|p
2027-12-25 Hari Raya Natal|r
2027-12-25 Hari Raya Saraswati|r
2027-12-26 Isra Mikraj|r"""


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and Row factory enabled."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Create tables if needed and seed default holiday/commemoration agendas."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agendas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_date TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                status INTEGER NOT NULL DEFAULT 0,
                pic TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                is_holiday INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE (event_date, title, is_holiday)
            );

            CREATE TABLE IF NOT EXISTS team_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agenda_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (agenda_id) REFERENCES agendas(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_agendas_date ON agendas(event_date);
            CREATE INDEX IF NOT EXISTS idx_members_agenda ON team_members(agenda_id);
            """
        )

        for line in RAW_HOLIDAYS.strip().splitlines():
            event_date = line[:10]
            name, code = line[11:].split("|", 1)
            category = "Hari raya" if code == "r" else "Peringatan"
            conn.execute(
                """
                INSERT OR IGNORE INTO agendas (event_date, title, category, is_holiday)
                VALUES (?, ?, ?, 1)
                """,
                (event_date, name, category),
            )


def list_agendas(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Return all agendas sorted by date along with their team members."""
    with get_connection(db_path) as conn:
        agenda_rows = conn.execute(
            """
            SELECT id, event_date, title, category, status, pic, notes, is_holiday
            FROM agendas
            ORDER BY event_date ASC, id ASC
            """
        ).fetchall()

        member_rows = conn.execute(
            """
            SELECT id, agenda_id, name, role
            FROM team_members
            ORDER BY id ASC
            """
        ).fetchall()

    members_by_agenda: dict[int, list[dict[str, Any]]] = {}
    for row in member_rows:
        members_by_agenda.setdefault(row["agenda_id"], []).append(
            {"id": row["id"], "name": row["name"], "role": row["role"]}
        )

    return [
        {
            "id": row["id"],
            "t": row["event_date"],
            "n": row["title"],
            "k": row["category"],
            "s": row["status"],
            "pic": row["pic"],
            "cat": row["notes"],
            "is_holiday": bool(row["is_holiday"]),
            "anggota": members_by_agenda.get(row["id"], []),
        }
        for row in agenda_rows
    ]


def create_agendas(
    title: str,
    category: str,
    event_date: str,
    repeat_weeks: int = 1,
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    """Insert one or more weekly-recurring custom agendas."""
    base_date = datetime.strptime(event_date, "%Y-%m-%d").date()
    weeks = max(1, min(52, int(repeat_weeks)))
    created_ids: list[int] = []

    with get_connection(db_path) as conn:
        for i in range(weeks):
            iso_date = (base_date + timedelta(days=i * 7)).isoformat()
            cursor = conn.execute(
                """
                INSERT INTO agendas (event_date, title, category, is_holiday)
                VALUES (?, ?, ?, 0)
                """,
                (iso_date, title, category),
            )
            created_ids.append(cursor.lastrowid)

    all_agendas = list_agendas(db_path)
    created_set = set(created_ids)
    return [item for item in all_agendas if item["id"] in created_set]


def update_agenda(
    agenda_id: int,
    status: int | None = None,
    pic: str | None = None,
    notes: str | None = None,
    db_path: Path = DB_PATH,
) -> dict[str, Any] | None:
    """Update status, PIC, or notes of an agenda."""
    fields: list[str] = []
    values: list[Any] = []

    if status is not None:
        fields.append("status = ?")
        values.append(max(0, min(3, int(status))))
    if pic is not None:
        fields.append("pic = ?")
        values.append(pic)
    if notes is not None:
        fields.append("notes = ?")
        values.append(notes)

    if not fields:
        return None

    fields.append("updated_at = datetime('now')")
    values.append(agenda_id)

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            f"UPDATE agendas SET {', '.join(fields)} WHERE id = ?",
            values,
        )
        if cursor.rowcount == 0:
            return None

    for item in list_agendas(db_path):
        if item["id"] == agenda_id:
            return item
    return None


def delete_agenda(agenda_id: int, db_path: Path = DB_PATH) -> tuple[bool, str]:
    """Delete a custom agenda. Holiday agendas cannot be deleted."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT is_holiday FROM agendas WHERE id = ?", (agenda_id,)
        ).fetchone()
        if row is None:
            return False, "not_found"
        if row["is_holiday"]:
            return False, "forbidden"
        conn.execute("DELETE FROM agendas WHERE id = ?", (agenda_id,))
        return True, "deleted"


def add_team_member(
    agenda_id: int, name: str, role: str, db_path: Path = DB_PATH
) -> dict[str, Any] | None:
    """Add a team member to an agenda."""
    with get_connection(db_path) as conn:
        exists = conn.execute(
            "SELECT 1 FROM agendas WHERE id = ?", (agenda_id,)
        ).fetchone()
        if exists is None:
            return None
        cursor = conn.execute(
            "INSERT INTO team_members (agenda_id, name, role) VALUES (?, ?, ?)",
            (agenda_id, name, role),
        )
        return {"id": cursor.lastrowid, "name": name, "role": role}


def delete_team_member(
    agenda_id: int, member_id: int, db_path: Path = DB_PATH
) -> bool:
    """Remove a team member from an agenda."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM team_members WHERE id = ? AND agenda_id = ?",
            (member_id, agenda_id),
        )
        return cursor.rowcount > 0
