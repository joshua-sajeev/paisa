from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend_python.core.config import DATABASE_URL

engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


def get_session():
    with SessionLocal() as session:
        yield session
