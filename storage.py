"""Module 05: SQLite & JSON File I/O with custom exception handling and auto-migration."""
from contextlib import closing
import json
import sqlite3
from pathlib import Path
from typing import List
from models import TaskCreate, TaskEntity, StatusType


class TaskNotFoundError(Exception):
    """Custom exception raised when a requested task ID does not exist."""
    pass


class StorageError(Exception):
    """Custom exception raised when database or file I/O fails."""
    pass


class StorageManager:
    def __init__(self, db_path: str = "project_pilot.db", seed: bool = True):
        self.db_path = db_path
        self._init_db(seed=seed)

    def _get_conn(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as exc:
            raise StorageError(f"Database connection failed: {exc}") from exc

    def _init_db(self, seed: bool = True) -> None:
        with closing(self._get_conn()) as conn, conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT,
                    goal_title TEXT DEFAULT 'General Task',
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    due_date TEXT,
                    tags_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            cols = [row["name"] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()]
            if "goal_title" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN goal_title TEXT DEFAULT 'General Task'")

            if seed:
                count = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
                if count == 0:
                    starter = [
                        TaskEntity(
                            "Setup Modular Architecture",
                            "Split code into models, storage, analytics, and AI service",
                            "Project Pilot Core Setup",
                            "High",
                            "done",
                            "2026-11-14",
                            ["python", "oop"],
                        ),
                        TaskEntity(
                            "Implement SSE & WebSockets",
                            "Real-time AI sub-task streaming and multi-tab board sync",
                            "Project Pilot Core Setup",
                            "High",
                            "in_progress",
                            "2026-11-16",
                            ["realtime", "fastapi"],
                        ),
                        TaskEntity(
                            "Run Pytest Coverage Suite",
                            "Verify REST endpoints, goal grouping, and rate limits",
                            "Project Pilot Core Setup",
                            "Medium",
                            "todo",
                            "2026-11-18",
                            ["testing", "pytest"],
                        ),
                    ]
                    for item in starter:
                        conn.execute(
                            """
                            INSERT INTO tasks (title, description, goal_title, priority, status, due_date, tags_json, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                item.title,
                                item.description,
                                item.goal_title,
                                item.priority,
                                item.status,
                                item.due_date,
                                json.dumps(item.tags),
                                item.created_at,
                            ),
                        )

    def _row_to_dict(self, row: sqlite3.Row) -> dict:
        data = dict(row)
        data["goal_title"] = (data.get("goal_title") or "").strip() or "General Task"
        data["tags"] = json.loads(data.pop("tags_json", "[]"))
        return data

    def get_all_tasks(self) -> List[dict]:
        with closing(self._get_conn()) as conn:
            rows = conn.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
            return [self._row_to_dict(r) for r in rows]

    def create_task(self, payload: TaskCreate) -> dict:
        entity = TaskEntity(
            title=payload.title.strip(),
            description=(payload.description or "").strip(),
            goal_title=(payload.goal_title or "").strip() or "General Task",
            priority=payload.priority,
            status=payload.status,
            due_date=payload.due_date or "2026-11-30",
            tags=payload.tags,
        )
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (title, description, goal_title, priority, status, due_date, tags_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entity.title,
                    entity.description,
                    entity.goal_title,
                    entity.priority,
                    entity.status,
                    entity.due_date,
                    json.dumps(entity.tags),
                    entity.created_at,
                ),
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return self._row_to_dict(row)

    def update_status(self, task_id: int, status: StatusType) -> dict:
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
            if cursor.rowcount == 0:
                raise TaskNotFoundError(f"Task {task_id} not found")
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return self._row_to_dict(row)

    def delete_task(self, task_id: int) -> None:
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            if cursor.rowcount == 0:
                raise TaskNotFoundError(f"Task {task_id} not found")

    def export_to_json_file(self, filepath: str) -> str:
        """File I/O: Exports all tasks (including goal_title hierarchy) to formatted JSON."""
        try:
            tasks = self.get_all_tasks()
            path = Path(filepath)
            path.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
            return str(path.resolve())
        except OSError as exc:
            raise StorageError(f"Failed to write backup JSON: {exc}") from exc