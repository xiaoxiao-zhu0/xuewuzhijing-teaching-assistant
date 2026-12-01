"""Database engine and session factory."""

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import DATABASE_URL


def _build_engine(url: str):
    connect_args = {}
    kwargs = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 20
        if url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
    instance = create_engine(url, connect_args=connect_args, pool_pre_ping=True, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(instance, "connect")
        def sqlite_pragmas(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=20000")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()
    return instance


engine = _build_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
USING_FALLBACK_DB = False


def _sqlite_add_missing_columns() -> None:
    if not str(engine.url).startswith("sqlite"):
        return

    alters = [
        ("knowledge", "title", "TEXT"),
        ("knowledge", "username", "TEXT"),
        ("knowledge", "file_path", "TEXT"),
        ("knowledge", "is_favorite", "BOOLEAN DEFAULT 0"),
        ("knowledge", "created_at", "DATETIME"),
        ("knowledge", "parse_status", "TEXT DEFAULT 'ready'"),
        ("knowledge", "parse_hint", "TEXT DEFAULT ''"),
        ("knowledge", "size_bytes", "INTEGER DEFAULT 0"),
        ("dialogues", "title", "TEXT"),
        ("dialogues", "username", "TEXT"),
        ("dialogues", "session_id", "TEXT"),
        ("dialogues", "updated_at", "DATETIME"),
        ("simulate_classes", "session_id", "TEXT"),
        # Users table new columns
        ("users", "email", "TEXT"),
        ("users", "nickname", "TEXT"),
        ("users", "avatar", "TEXT"),
        ("users", "role", "TEXT DEFAULT 'student'"),
        ("users", "status", "TEXT DEFAULT 'active'"),
        ("users", "login_count", "INTEGER DEFAULT 0"),
        ("users", "token_version", "INTEGER DEFAULT 0"),
        ("courses", "username", "TEXT"),
        ("upload_assets", "deletion_pending", "BOOLEAN NOT NULL DEFAULT 0"),
    ]

    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS app_schema_versions (version INTEGER PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"))
        newest = conn.execute(text("SELECT MAX(version) FROM app_schema_versions")).scalar() or 0
        if newest > 4:
            raise RuntimeError("数据库版本高于本程序，不能向后迁移")
        for table, col, sql_type in alters:
            columns = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
            if columns and not any(row[1] == col for row in columns):
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {sql_type}"))
        for table in ('courses', 'knowledge', 'dialogues'):
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_owner ON {table}(username)"))
        conn.execute(text("INSERT OR IGNORE INTO app_schema_versions(version) VALUES (4)"))


def init_db() -> None:
    from app.models.base import Base
    
    # Import all models to ensure they're registered with Base
    import app.models  # noqa: F401
    
    # Import auth User model to ensure it's registered
    from app.routers.auth import User  # noqa: F401

    try:
        Base.metadata.create_all(bind=engine)
        _sqlite_add_missing_columns()
    except SQLAlchemyError as exc:
        raise RuntimeError("数据库初始化失败；已停止启动以保护持久化数据") from exc
