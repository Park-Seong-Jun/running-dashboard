from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from db.models import Base
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _migrate():
    """기존 DB에 누락된 컬럼을 런타임에 추가 (SQLite ALTER TABLE)"""
    with engine.connect() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(ai_analyses)"))}
        if "comment_ids" not in cols:
            conn.execute(text("ALTER TABLE ai_analyses ADD COLUMN comment_ids TEXT"))
            conn.commit()


def init_db():
    """테이블 생성 (최초 실행 시) + 스키마 마이그레이션"""
    Base.metadata.create_all(bind=engine)
    _migrate()


def get_db():
    """FastAPI dependency injection용"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
