"""HTTP server and REST API for Agenda Publikasi & Dokumentasi."""

from __future__ import annotations

import json
import mimetypes
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import db

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

AGENDA_ITEM_RE = re.compile(r"^/api/agendas/(\d+)$")
MEMBERS_RE = re.compile(r"^/api/agendas/(\d+)/members$")
MEMBER_ITEM_RE = re.compile(r"^/api/agendas/(\d+)/members/(\d+)$")


class AgendaHandler(BaseHTTPRequestHandler):
    """Serves static frontend assets and JSON API endpoints backed by SQLite."""

    server_version = "AgendaPublikasiHTTP/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        print(f"[{self.log_date_time_string()}] {format % args}")

    def _send_json(self, status: HTTPStatus, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, file_path: Path) -> None:
        if not file_path.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "File tidak ditemukan"})
            return
        content = file_path.read_bytes()
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if file_path.suffix == ".html":
            mime_type = "text/html; charset=utf-8"
        elif file_path.suffix == ".css":
            mime_type = "text/css; charset=utf-8"
        elif file_path.suffix == ".js":
            mime_type = "application/javascript; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _read_json_body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path

        if path == "/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return

        if path == "/":
            self._send_file(TEMPLATES_DIR / "index.html")
            return

        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            target = (STATIC_DIR / rel).resolve()
            if STATIC_DIR.resolve() not in target.parents:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Akses ditolak"})
                return
            self._send_file(target)
            return

        if path == "/api/agendas":
            self._send_json(HTTPStatus.OK, {"agendas": db.list_agendas()})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint tidak ditemukan"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        data = self._read_json_body()
        if data is None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON tidak valid"})
            return

        if path == "/api/agendas":
            title = str(data.get("title", "")).strip()
            category = str(data.get("category", "")).strip() or "Konten sosmed"
            event_date = str(data.get("event_date", "")).strip()
            repeat_weeks = data.get("repeat_weeks", 1)

            if not title or not event_date:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "Nama agenda dan tanggal wajib diisi"},
                )
                return

            try:
                created = db.create_agendas(
                    title=title,
                    category=category,
                    event_date=event_date,
                    repeat_weeks=int(repeat_weeks),
                )
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "Format tanggal atau pengulangan tidak valid"},
                )
                return

            self._send_json(HTTPStatus.CREATED, {"agendas": created})
            return

        match = MEMBERS_RE.match(path)
        if match:
            agenda_id = int(match.group(1))
            name = str(data.get("name", "")).strip()
            role = str(data.get("role", "")).strip() or "Desain"
            if not name:
                self._send_json(
                    HTTPStatus.BAD_REQUEST, {"error": "Nama anggota wajib diisi"}
                )
                return
            member = db.add_team_member(agenda_id, name, role)
            if member is None:
                self._send_json(
                    HTTPStatus.NOT_FOUND, {"error": "Agenda tidak ditemukan"}
                )
                return
            self._send_json(HTTPStatus.CREATED, {"member": member})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint tidak ditemukan"})

    def do_PATCH(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        match = AGENDA_ITEM_RE.match(path)
        if not match:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint tidak ditemukan"})
            return

        data = self._read_json_body()
        if data is None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON tidak valid"})
            return

        agenda_id = int(match.group(1))
        status = data.get("status")
        pic = data.get("pic")
        notes = data.get("notes")

        try:
            updated = db.update_agenda(
                agenda_id=agenda_id,
                status=int(status) if status is not None else None,
                pic=str(pic) if pic is not None else None,
                notes=str(notes) if notes is not None else None,
            )
        except ValueError:
            self._send_json(
                HTTPStatus.BAD_REQUEST, {"error": "Nilai status tidak valid"}
            )
            return

        if updated is None:
            self._send_json(
                HTTPStatus.NOT_FOUND, {"error": "Agenda tidak ditemukan"}
            )
            return

        self._send_json(HTTPStatus.OK, {"agenda": updated})

    def do_DELETE(self) -> None:  # noqa: N802
        path = urlparse(self.path).path

        match_member = MEMBER_ITEM_RE.match(path)
        if match_member:
            agenda_id = int(match_member.group(1))
            member_id = int(match_member.group(2))
            if not db.delete_team_member(agenda_id, member_id):
                self._send_json(
                    HTTPStatus.NOT_FOUND, {"error": "Anggota tidak ditemukan"}
                )
                return
            self._send_json(HTTPStatus.OK, {"deleted": True})
            return

        match_agenda = AGENDA_ITEM_RE.match(path)
        if match_agenda:
            agenda_id = int(match_agenda.group(1))
            ok, reason = db.delete_agenda(agenda_id)
            if not ok:
                if reason == "forbidden":
                    self._send_json(
                        HTTPStatus.FORBIDDEN,
                        {"error": "Agenda hari raya bawaan tidak dapat dihapus"},
                    )
                else:
                    self._send_json(
                        HTTPStatus.NOT_FOUND, {"error": "Agenda tidak ditemukan"}
                    )
                return
            self._send_json(HTTPStatus.OK, {"deleted": True})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint tidak ditemukan"})


def run_server(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Initialize SQLite database and start the HTTP server."""
    db.init_db()
    server = ThreadingHTTPServer((host, port), AgendaHandler)
    print(f"Server berjalan di http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        server.server_close()


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    run_server(host=host, port=port)
