from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db.models import Base
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """테이블 생성 (최초 실행 시)"""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency injection용"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
