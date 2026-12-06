"""MongoDB access. Uses mongomock (in-memory) when MONGO_URI starts with 'mongomock'."""
import logging
import threading

from app.config import settings

log = logging.getLogger("assetpulse.db")
_client = None
_lock = threading.Lock()

COLLECTIONS = ["users", "assets", "readings", "daily_aggregates", "predictions",
               "maintenance", "reports", "uploads"]


def get_client():
    global _client
    with _lock:
        if _client is None:
            if settings.is_mock_db:
                import mongomock
                _client = mongomock.MongoClient()
                log.warning("Using in-memory mongomock database - data is lost on restart.")
            else:
                from pymongo import MongoClient
                _client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)
    return _client


def get_db():
    return get_client()[settings.MONGO_DB]


def reset_client() -> None:
    """Drop the cached client (used by tests)."""
    global _client
    with _lock:
        _client = None


def init_indexes() -> None:
    """Create indexes. Unique indexes are skipped on mongomock (slow, in-memory only)."""
    db = get_db()
    if settings.is_mock_db:
        return
    db.users.create_index("email", unique=True)
    db.users.create_index("user_id", unique=True)
    db.assets.create_index("asset_id", unique=True)
    db.readings.create_index([("asset_id", 1), ("timestamp", 1)], unique=True)
    db.daily_aggregates.create_index([("asset_id", 1), ("date", 1)], unique=True)
    db.predictions.create_index([("asset_id", 1), ("predicted_at", -1)])
    db.maintenance.create_index("maintenance_id", unique=True)
    db.maintenance.create_index([("asset_id", 1), ("status", 1)])
    db.reports.create_index("report_id", unique=True)
    db.uploads.create_index("upload_id", unique=True)
