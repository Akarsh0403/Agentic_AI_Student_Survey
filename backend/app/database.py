# SWE 645 HW3 - Student Survey | Author: Akarsh Reddy Sattu
# Database engine + session setup. Reads DATABASE_URL (MySQL on Amazon RDS in prod),
# falling back to a local SQLite file for development.
import os
from sqlmodel import SQLModel, Session, create_engine

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./survey.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)


def init_db(retries: int = 30, delay: float = 2.0) -> None:
    """Create tables if they don't exist, retrying while the database starts up."""
    import time
    for attempt in range(1, retries + 1):
        try:
            SQLModel.metadata.create_all(engine)
            return
        except Exception as exc:  # DB not reachable yet (e.g. MySQL pod still booting)
            if attempt == retries:
                raise
            print(f"Database not ready ({exc.__class__.__name__}), retry {attempt}/{retries}...", flush=True)
            time.sleep(delay)


def get_session():
    """FastAPI dependency that yields a DB session per request."""
    with Session(engine) as session:
        yield session
