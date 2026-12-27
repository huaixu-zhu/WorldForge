"""SQLite 连接与建表。

V1.0 使用标准库 sqlite3，表结构以 docs/DATABASE.md 为准。
后续业务代码通过 get_connection() 获取连接，不在此处编写业务逻辑。
"""

import sqlite3
from contextlib import contextmanager

from app.core.config import DATA_DIR, DATABASE_PATH

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_projects_updated_at
ON projects(updated_at);

CREATE TABLE IF NOT EXISTS maps (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL UNIQUE,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    seed INTEGER,
    generator_version TEXT,
    map_data TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
    CHECK(width > 0),
    CHECK(height > 0)
);

CREATE TABLE IF NOT EXISTS ai_operations (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    map_id TEXT NOT NULL,
    message TEXT,
    tool_name TEXT NOT NULL,
    arguments TEXT NOT NULL,
    result_summary TEXT,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY(map_id) REFERENCES maps(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ai_operations_map
ON ai_operations(map_id, created_at);
"""


@contextmanager
def get_connection():
    """提供带外键约束与事务控制的 SQLite 连接。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    """首次启动时创建表；已存在则不做改动。"""
    with get_connection() as connection:
        connection.executescript(SCHEMA_SQL)
