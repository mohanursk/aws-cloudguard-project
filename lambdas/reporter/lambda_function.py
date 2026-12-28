import html
import json
import os
from datetime import datetime, timedelta, timezone

import boto3

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET_NAME"]

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def load_items():
    items, kwargs = [], {}
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp["Items"])
        if "LastEvaluatedKey" not in resp:
            return items
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def plain(value):
    if hasattr(value, "as_tuple"):
        return int(value) if value == int(value) else float(value)
    return value


def lambda_handler(event, context):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=24)

    latest = {}
    for item in load_items():
        try:
            ts = datetime.fromisoformat(item["detected_at"])
        except ValueError:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts < cutoff:
            continue
        key = (item["resource_id"], item.get("finding_type", ""))
        if key not in latest or ts > latest[key][0]:
            latest[key] = (ts, item)

    findings = sorted(
        (i for _, i in latest.values()),
        key=lambda i: (SEVERITY_ORDER.get(i.get("severity"), 9), i["resource_id"]),
    )

    by_category = {}
    for f in findings:
        cat = f.get("category", "other")
        by_category[cat] = by_category.get(cat, 0) + 1

    report = {
        "generated_at": now.isoformat(),
        "window": "last 24 hours",
        "total": len(findings),
        "by_category": by_category,
        "findings": [{k: plain(v) for k, v in f.items()} for f in findings],
    }

    rows = "".join(
        "<tr><td>{sev}</td><td>{cat}</td><td>{rid}</td><td>{det}</td></tr>".format(
            sev=html.escape(str(f.get("severity", ""))),
            cat=html.escape(str(f.get("category", ""))),
            rid=html.escape(str(f["resource_id"])),
            det=html.escape(str(f.get("details", ""))),
        )
        for f in findings
    )
    summary = ", ".join(f"{k}: {v}" for k, v in by_category.items()) or "none"
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>CloudGuard report</title>
<style>
body{{font-family:Arial,sans-serif;margin:32px;color:#222}}
table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ddd;padding:8px;text-align:left;font-size:14px}}
th{{background:#f3f3f3}}
</style></head><body>
<h1>CloudGuard report</h1>
<p>Generated {now:%Y-%m-%d %H:%M} UTC. Findings in the last 24 hours: <b>{len(findings)}</b> ({html.escape(summary)})</p>
<table><tr><th>Severity</th><th>Category</th><th>Resource</th><th>Details</th></tr>
{rows}</table></body></html>"""

    body = json.dumps(report, indent=2, default=str)
    s3.put_object(Bucket=BUCKET, Key="report.json", Body=body, ContentType="application/json")
    s3.put_object(Bucket=BUCKET, Key="index.html", Body=page, ContentType="text/html; charset=utf-8")
    s3.put_object(Bucket=BUCKET, Key=f"history/{now:%Y-%m-%d}.json", Body=body, ContentType="application/json")

    print(f"Report written. Findings: {len(findings)}")
    return {"total": len(findings)}