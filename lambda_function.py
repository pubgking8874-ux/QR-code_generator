"""
AWS Lambda Function: qr-generator-logger
─────────────────────────────────────────
Triggered by the Flask backend via a Lambda Function URL.
Writes a structured JSON log entry to an Amazon S3 bucket.

Environment variables (set in Lambda console):
  S3_BUCKET_NAME  — target S3 bucket (default: qr-generator-logs)

Required IAM permissions for the Lambda execution role:
  s3:PutObject on arn:aws:s3:::<S3_BUCKET_NAME>/*

Deploy steps:
  1. Zip this file:  zip lambda.zip lambda_function.py
  2. AWS Console → Lambda → Create function (Python 3.12)
  3. Upload lambda.zip
  4. Set env var S3_BUCKET_NAME
  5. Enable Function URL (Auth type: NONE for quick start)
  6. Copy the Function URL → set LAMBDA_FUNCTION_URL in Flask
"""

import json
import os
import uuid
import datetime
import boto3

s3     = boto3.client("s3")
BUCKET = os.environ.get("S3_BUCKET_NAME", "new-logs-for-qr")


def lambda_handler(event, context):
    try:
        # Function URL wraps the body as a string
        raw  = event.get("body", event)
        body = json.loads(raw) if isinstance(raw, str) else raw

        record = {
            "log_id":     str(uuid.uuid4()),
            "logged_at":  datetime.datetime.utcnow().isoformat() + "Z",
            **body,
        }

        now = datetime.datetime.utcnow()
        key = f"logs/{now.year}/{now.month:02d}/{now.day:02d}/{record['log_id']}.json"

        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=json.dumps(record, indent=2),
            ContentType="application/json",
        )

        return {
            "statusCode": 200,
            "body": json.dumps({"status": "logged", "key": key}),
        }

    except Exception as exc:
        return {
            "statusCode": 500,
            "body": json.dumps({"status": "error", "message": str(exc)}),
        }
