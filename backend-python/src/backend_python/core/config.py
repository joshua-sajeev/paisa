import os

from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")
DB_SSLMODE = os.getenv("DB_SSLMODE", "disable")

if not all([DB_USER, DB_PASSWORD, DB_NAME]):
    raise ValueError("Missing database environment variables")

DATABASE_URL = (
    f"postgresql+psycopg://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    f"?sslmode={DB_SSLMODE}"
)

_raw_pin_hash = os.getenv("APP_PIN_HASH")
if not _raw_pin_hash:
    raise ValueError("APP_PIN_HASH environment variable is required")
APP_PIN_HASH: str = _raw_pin_hash
SESSION_TTL_MINUTES = int(os.getenv("SESSION_TTL_MINUTES", 3))
LOGIN_RATE_BURST = int(os.getenv("LOGIN_RATE_BURST", 3))
LOGIN_RATE_PER_MINUTE = int(os.getenv("LOGIN_RATE_PER_MINUTE", 3))
