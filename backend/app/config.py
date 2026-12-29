"""Application settings, read from environment variables (see .env.example)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
PROJECT_ROOT = BASE_DIR.parent                              # repository root

DEFAULT_JWT_SECRET = "dev-only-change-me-please-use-a-long-random-string"


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    APP_NAME = "AssetPulse AI"
    APP_VERSION = "1.0.0"

    # --- database -----------------------------------------------------
    # "mongomock://local" = in-memory database (no MongoDB needed; data is lost on restart).
    # Use e.g. mongodb://mongo:27017 for a real MongoDB (docker-compose does this).
    MONGO_URI = os.getenv("MONGO_URI", "mongomock://local")
    MONGO_DB = os.getenv("MONGO_DB", "assetpulse")

    # --- security -----------------------------------------------------
    JWT_SECRET = os.getenv("JWT_SECRET", DEFAULT_JWT_SECRET)
    JWT_ALGORITHM = "HS256"
    ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "480"))
    ALLOW_SELF_REGISTRATION = _bool("ALLOW_SELF_REGISTRATION", "true")
    CORS_ORIGINS = [o.strip() for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000,http://localhost:8080").split(",") if o.strip()]

    # --- seed data ----------------------------------------------------
    SEED_DEMO_DATA = _bool("SEED_DEMO_DATA", "true")      # load sample fleet + demo users when DB is empty
    DEMO_PASSWORD_ADMIN = os.getenv("DEMO_PASSWORD_ADMIN", "Admin@123")
    DEMO_PASSWORD_MANAGER = os.getenv("DEMO_PASSWORD_MANAGER", "Manager@123")
    DEMO_PASSWORD_TECH = os.getenv("DEMO_PASSWORD_TECH", "Tech@1234")

    # --- files --------------------------------------------------------
    DATA_DIR = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data")))
    STORAGE_DIR = Path(os.getenv("STORAGE_DIR", str(BASE_DIR / "storage")))
    MODEL_DIR = Path(os.getenv("MODEL_DIR", str(BASE_DIR / "app" / "ml_models" / "artifacts")))
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))

    # --- AWS ----------------------------------------------------------
    S3_BUCKET = os.getenv("S3_BUCKET", "")                  # empty = store files on local disk
    AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")

    # --- Generative AI ------------------------------------------------
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()   # used first when set
    GEMINI_MODELS = [m.strip() for m in (os.getenv("GEMINI_MODEL") or
                     "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-flash-lite-latest").split(",") if m.strip()]
    LLM_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")        # both keys empty = offline grounded templates
    LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")
    LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "30"))

    @property
    def is_mock_db(self) -> bool:
        return self.MONGO_URI.startswith("mongomock")


settings = Settings()
