import os
from contextlib import contextmanager
from typing import Generator
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

load_dotenv()


def _normalize_db_url(url: str) -> str:
    """Railway и др. облака: часто нужен SSL; DSN иногда с префиксом postgres://."""
    u = url.strip()
    if u.startswith("postgres://"):
        u = "postgresql://" + u[len("postgres://") :]
    parsed = urlparse(u)
    host = (parsed.hostname or "").lower()
    if host == "postgres" and not os.path.exists("/.dockerenv"):
        raise ValueError(
            'DB_URL указывает на хост "postgres" — так бывает только в Docker Compose. '
            "На Mac вставьте из Railway полный URL с хостом вида *.railway.app "
            "(Variables → DATABASE_URL / DATABASE_PUBLIC_URL), сохраните .env и снова: "
            "set -a && source .env && set +a"
        )
    if host in ("", "localhost", "127.0.0.1", "::1"):
        return u
    q = parse_qs(parsed.query, keep_blank_values=True)
    if "sslmode" not in q:
        q["sslmode"] = ["require"]
    query = urlencode(q, doseq=True)
    return urlunparse(parsed._replace(query=query))


def _raw_db_url() -> str:
    """Railway Postgres обычно даёт DATABASE_URL; локально в .env — DB_URL."""
    url = os.environ.get("DB_URL") or os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError(
            "Задайте переменную окружения DB_URL или DATABASE_URL "
            "(в Railway: добавьте переменную или подключите сервис Postgres — "
            "там появится DATABASE_URL)."
        )
    return url


DATABASE_URL = _normalize_db_url(_raw_db_url())

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


@contextmanager
def get_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
