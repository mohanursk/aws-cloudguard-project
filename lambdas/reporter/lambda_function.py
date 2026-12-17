"""cloudguard-reporter: reads the last 24 h of findings from DynamoDB, keeps the
newest per (resource_id, finding_type), and writes report.json, index.html and
a dated history file to S3."""
import html
import json
import os
from datetime import datetime, timedelta, timezone

import boto3

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET_NAME"]

SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def scan_all():
    items, kwargs = [], {}
    while True:
        resp = table.scan(**kwargs)
        items += resp["Items"]
        if "LastEvaluatedKey" not in resp:
            return items
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def lambda_handler(event, context):
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(hours=24)).isoformat()

    latest = {}
    for item in scan_all():
        if item["detected_at"] < cutoff:
            continue
        key = (item["resource_id"], item.get("finding_type", ""))  # dedupe fix
        if key not in latest or item["detected_at"] > latest[key]["detected_at"]:
            latest[key] = item

    findings = sorted(
        latest.values(),
        key=lambda i: (SEVERITY_ORDER.get(i.get("severity"), 3), i["resource_id"]),
    )

    rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            html.escape(str(f.get("severity", ""))),
            html.escape(str(f.get("category", ""))),
            html.escape(str(f["resource_id"])),
            html.escape(str(f.get("detail", ""))),
        )
        for f in findings
    )
    page = (
        "<!doctype html><meta charset='utf-8'><title>CloudGuard report</title>"
        "<h1>CloudGuard report</h1>"
        f"<p>Generated {now:%Y-%m-%d %H:%M} UTC | Total: {len(findings)}</p>"
        "<table border='1' cellpadding='6'>"
        "<tr><th>Severity</th><th>Category</th><th>Resource</th><th>Detail</th></tr>"
        f"{rows}</table>"
    )

    body = json.dumps({"generated_at": now.isoformat(), "total": len(findings),
                       "findings": findings}, default=str)

    s3.put_object(Bucket=BUCKET, Key="report.json", Body=body, ContentType="application/json")
    s3.put_object(Bucket=BUCKET, Key="index.html", Body=page, ContentType="text/html")
    s3.put_object(Bucket=BUCKET, Key=f"history/{now:%Y-%m-%d}.json", Body=body,
                  ContentType="application/json")

    return {"total": len(findings)}
