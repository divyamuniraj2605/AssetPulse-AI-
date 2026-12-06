"""Load demo users + the sample fleet (through the real ETL pipeline) when the database is empty."""
import logging
import os

from app.config import settings
from app.etl.pipeline import run_pipeline
from app.services import auth_service, ml_service

log = logging.getLogger("assetpulse.seed")

DEMO_USERS = [
    ("Alice Admin", "admin@assetpulse.local", "DEMO_PASSWORD_ADMIN", "admin"),
    ("Mark Manager", "manager@assetpulse.local", "DEMO_PASSWORD_MANAGER", "manager"),
    ("Tina Technician", "tech1@assetpulse.local", "DEMO_PASSWORD_TECH", "technician"),
    ("Ravi Technician", "tech2@assetpulse.local", "DEMO_PASSWORD_TECH", "technician"),
]


def bootstrap(db) -> None:
    if db.users.count_documents({}) > 0:
        return
    if settings.SEED_DEMO_DATA:
        seed_demo(db)
        return
    email, pwd = os.getenv("ADMIN_EMAIL"), os.getenv("ADMIN_PASSWORD")
    if email and pwd:
        auth_service.create_user(db, "Administrator", email, pwd, "admin")
        log.info("Created initial admin user %s", email)
    else:
        log.warning("Database has no users. Set ADMIN_EMAIL and ADMIN_PASSWORD (or SEED_DEMO_DATA=true).")


def seed_demo(db) -> None:
    log.info("Seeding demo users and sample fleet...")
    for name, email, pwd_attr, role in DEMO_USERS:
        auth_service.create_user(db, name, email, getattr(settings, pwd_attr), role)
    sample = settings.DATA_DIR / "sample"
    for dtype, fname in (("assets", "assets.csv"), ("readings", "sensor_readings.csv"),
                         ("maintenance", "maintenance_records.csv")):
        path = sample / fname
        if not path.exists():
            log.warning("Sample file missing: %s", path)
            continue
        run_pipeline(db, str(path), fname, dtype, archive=False)
    ml_service.predict_all(db)
    log.info("Seed complete: %s assets, %s readings", db.assets.count_documents({}), db.readings.count_documents({}))
