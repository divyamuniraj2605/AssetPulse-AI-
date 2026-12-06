"""File storage: Amazon S3 when S3_BUCKET is set, otherwise the local disk."""
import logging
from pathlib import Path

from app.config import settings

log = logging.getLogger("assetpulse.storage")


def save_file(key: str, content: bytes, content_type: str = "application/octet-stream") -> str:
    """Store bytes under `key` and return a location string (s3://... or a local path)."""
    key = key.lstrip("/").replace("..", "_")
    if settings.S3_BUCKET:
        import boto3  # imported lazily so local runs do not need AWS configured

        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        s3.put_object(Bucket=settings.S3_BUCKET, Key=key, Body=content, ContentType=content_type,
                      ServerSideEncryption="AES256")
        log.info("Saved s3://%s/%s", settings.S3_BUCKET, key)
        return f"s3://{settings.S3_BUCKET}/{key}"
    path = Path(settings.STORAGE_DIR) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    log.info("Saved %s", path)
    return str(path)
