"""SQLite connection management and first-run data."""

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from flask import current_app, g

from app.modules.catalog import search_services

_SCHEMA_VERSION = 1
_MEMORY_KEY = "civic_database_memory"


def _connect(location, *, uri=False):
    db = sqlite3.connect(location, uri=uri, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def get_db():
    """Reuse one connection within the current Flask application context."""
    if "db" not in g:
        memory = current_app.extensions.get(_MEMORY_KEY)
        g.db = _connect(memory[0], uri=True) if memory else _connect(current_app.config["DATABASE"])
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    if str(app.config["DATABASE"]) == ":memory:":
        location = f"file:civic-{uuid4().hex}?mode=memory&cache=shared"
        app.extensions[_MEMORY_KEY] = (location, _connect(location, uri=True))
    else:
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def write_transaction():
    """Acquire the SQLite writer before reading values used for updates."""
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    with db:
        yield db


def _version(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


def _seed_catalog(db):
    for service in search_services():
        schedule = service.schedule
        db.execute("INSERT OR IGNORE INTO categories(name) VALUES (?)", (service.category,))
        db.execute(
            """
            INSERT OR IGNORE INTO services (
                id, name, category, description, requirements, steps, location, hours,
                is_bookable, weekdays, times, duration, capacity, fields
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                service.id, service.name, service.category, service.description,
                json.dumps(service.requirements, ensure_ascii=False),
                json.dumps(service.steps, ensure_ascii=False),
                service.location or "", service.hours or "", service.bookable,
                json.dumps(sorted(schedule.weekdays) if schedule else []),
                json.dumps(schedule.times if schedule else []),
                schedule.duration if schedule else 20,
                schedule.capacity if schedule else 3,
                json.dumps([asdict(field) for field in schedule.fields] if schedule else [], ensure_ascii=False),
            ),
        )


def _seed_notices(db):
    db.executemany(
        """
        INSERT OR IGNORE INTO notices(id, title, body, published_at)
        VALUES (?, ?, ?, strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
        """,
        [
            (
                1, "便民服务大厅使用说明",
                "本系统以课程实验样例演示事项查询和预约流程。可以先浏览服务和办理要求。"
                "注册并登录后，可选择开放时段提交申请，在个人中心查看处理状态。",
            ),
            (
                2, "线上预约到访提示",
                "请在预约状态变为已确认后按回执所示时段到访。出发前可再查看服务详情，"
                "核对办理地点和所需材料。如需取消，请在预约开始前操作。",
            ),
            (
                3, "社区门诊挂号须知",
                "门诊挂号可按科室和就诊类型提交预约。系统展示的是本地实验样例，"
                "实际就诊时间与地点请通过当地服务机构查询。",
            ),
        ],
    )


def init_db():
    """Bootstrap the schema and reference data once, without replacing user data."""
    db = get_db()
    version = _version(db)
    if version == _SCHEMA_VERSION:
        return
    if version != 0:
        raise RuntimeError(f"不支持的数据库版本 {version}。")

    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8-sig")
    db.executescript(schema)
    with write_transaction() as db:
        if _version(db) == 0:
            _seed_catalog(db)
            _seed_notices(db)
            db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")


def ensure_database():
    """Make a fresh installation usable on its first run."""
    init_db()
