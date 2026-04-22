"""
默认把 `QLAB_DATABASE_URL` 指到内存 SQLite，避免导入 API 时强依赖本机 Postgres / psycopg。
（会覆盖进程内环境变量，以便覆盖仓库根 `.env` 中的 PostgreSQL 连接串。）

对真实 PostgreSQL 跑集成测试时：`QLAB_TEST_DATABASE_URL=postgresql+... pytest ...`
"""

from __future__ import annotations

import os

os.environ["QLAB_DATABASE_URL"] = os.environ.get(
    "QLAB_TEST_DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)
