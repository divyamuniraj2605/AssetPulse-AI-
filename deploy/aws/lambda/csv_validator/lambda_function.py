"""AWS Lambda: validate a CSV when it lands in the S3 `uploads/` prefix.

Trigger : S3 -> ObjectCreated (prefix `uploads/`, suffix `.csv`)
Output  : a JSON verdict written to `validation/<original key>.json` in the same bucket,
          plus a structured log line (visible in CloudWatch Logs).
Runtime : Python 3.12, no extra packages (boto3 is provided by Lambda).
IAM     : s3:GetObject on uploads/*, s3:PutObject on validation/*, logs:* (see ../iam/lambda_policy.json)

The backend's ETL does the full cleaning; this function is a cheap early check that gives
fast feedback ("your file is missing column X") without running the application.
"""
import csv
import io
import json
import logging
import urllib.parse

logger = logging.getLogger()
logger.setLevel(logging.INFO)

REQUIRED = {
    "readings": ["asset_id", "timestamp", "temperature", "vibration", "pressure", "rotational_speed", "current", "operating_hours"],
    "assets": ["asset_id", "asset_name", "machine_type"],
    "maintenance": ["asset_id", "issue", "priority", "scheduled_date"],
}
MAX_BYTES = 10 * 1024 * 1024


def detect_type(key: str) -> str | None:
    name = key.lower().rsplit("/", 1)[-1]
    for t in REQUIRED:
        if t in name or (t == "readings" and "sensor" in name):
            return t
    return None


def validate_csv(content: bytes, dataset_type: str) -> dict:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    headers = [h.strip().lower().replace(" ", "_") for h in (reader.fieldnames or [])]
    missing = [c for c in REQUIRED[dataset_type] if c not in headers]
    rows = sum(1 for _ in reader)
    problems = []
    if missing:
        problems.append(f"Missing required column(s): {', '.join(missing)}")
    if rows == 0:
        problems.append("File has no data rows")
    return {"dataset_type": dataset_type, "valid": not problems, "rows": rows, "columns": headers,
            "missing_columns": missing, "problems": problems}


def lambda_handler(event, context):
    import boto3  # imported here so unit tests can run without AWS libraries
    s3 = boto3.client("s3")
    results = []
    for rec in event.get("Records", []):
        bucket = rec["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(rec["s3"]["object"]["key"])
        size = rec["s3"]["object"].get("size", 0)
        dtype = detect_type(key)
        if size > MAX_BYTES:
            verdict = {"valid": False, "problems": [f"File larger than {MAX_BYTES // 1024 // 1024} MB"]}
        elif dtype is None:
            verdict = {"valid": False, "problems": ["Cannot tell the dataset type from the file name "
                                                    "(name must contain readings, assets or maintenance)"]}
        else:
            body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
            verdict = validate_csv(body, dtype)
        verdict.update({"bucket": bucket, "key": key})
        s3.put_object(Bucket=bucket, Key=f"validation/{key}.json", Body=json.dumps(verdict).encode(),
                      ContentType="application/json", ServerSideEncryption="AES256")
        logger.info(json.dumps({"event": "csv_validation", **{k: verdict.get(k) for k in ("key", "valid", "rows", "problems")}}))
        results.append(verdict)
    return {"statusCode": 200, "body": json.dumps(results)}
