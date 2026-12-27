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

DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"

_raw_pin_hash = os.getenv("APP_PIN_HASH")
if not DEMO_MODE and not _raw_pin_hash:
    raise ValueError("APP_PIN_HASH environment variable is required")
APP_PIN_HASH: str = _raw_pin_hash or ""
SESSION_TTL_MINUTES = int(os.getenv("SESSION_TTL_MINUTES", "30"))

LOGIN_RATE_BURST = int(os.getenv("LOGIN_RATE_BURST", "5"))
LOGIN_RATE_PER_MINUTE = int(os.getenv("LOGIN_RATE_PER_MINUTE", "5"))

COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true"
