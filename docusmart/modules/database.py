import sqlite3
import os
from datetime import datetime
import config


class DatabaseManager:
    def __init__(self):
        os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
        self.db_path = config.DB_PATH
        self.init_db()

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    content_text TEXT,
                    upload_time TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS extracted_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL,
                    field_name TEXT NOT NULL,
                    field_value TEXT,
                    extraction_time TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents(id)
                )
            """)
            conn.commit()

    def save_document(self, filename: str, file_type: str, content_text: str) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO documents (filename, file_type, content_text, upload_time) VALUES (?, ?, ?, ?)",
                (filename, file_type, content_text, datetime.now().isoformat())
            )
            conn.commit()
            return cur.lastrowid

    def save_extracted_data(self, document_id: int, field_name: str, field_value: str):
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO extracted_data (document_id, field_name, field_value, extraction_time) VALUES (?, ?, ?, ?)",
                (document_id, field_name, str(field_value), datetime.now().isoformat())
            )
            conn.commit()

    def get_all_documents(self) -> list:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY upload_time DESC").fetchall()
            return [dict(r) for r in rows]

    def get_extracted_data(self, doc_id=None) -> list:
        with self._conn() as conn:
            if doc_id is not None:
                rows = conn.execute(
                    "SELECT * FROM extracted_data WHERE document_id=? ORDER BY id",
                    (doc_id,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM extracted_data ORDER BY id").fetchall()
            return [dict(r) for r in rows]

    def delete_document(self, doc_id: int):
        with self._conn() as conn:
            conn.execute("DELETE FROM extracted_data WHERE document_id=?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            conn.commit()

    def search_extracted_data(self, query: str) -> list:
        with self._conn() as conn:
            like = f"%{query}%"
            rows = conn.execute(
                """SELECT ed.*, d.filename FROM extracted_data ed
                   JOIN documents d ON ed.document_id = d.id
                   WHERE ed.field_name LIKE ? OR ed.field_value LIKE ?
                   ORDER BY ed.id""",
                (like, like)
            ).fetchall()
            return [dict(r) for r in rows]
