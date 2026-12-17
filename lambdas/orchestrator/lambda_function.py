"""cloudguard-orchestrator: runs the scanners, then the reporter, then sends
one summary email via SNS. Triggered daily by EventBridge Scheduler."""
import json
import os

import boto3

lam = boto3.client("lambda")
sns = boto3.client("sns")

TOPIC_ARN = os.environ["TOPIC_ARN"]
REPORTER = "cloudguard-reporter"
SCANNERS = [
    ("Cost", "cloudguard-cost-scanner"),
    ("Security", "cloudguard-security-scanner"),
    ("Governance", "cloudguard-tag-auditor"),
]


def run(function_name):
    resp = lam.invoke(FunctionName=function_name, InvocationType="RequestResponse")
    payload = json.loads(resp["Payload"].read() or "{}")
    if resp.get("FunctionError"):
        raise RuntimeError(f"{function_name} failed: {payload}")
    return payload


def lambda_handler(event, context):
    lines, total = [], 0

    for label, fn in SCANNERS:
        try:
            n = run(fn).get("findings", 0)
            total += n
            lines.append(f"- {label}: {n} finding(s)")
        except Exception as exc:  # one failing scanner must not stop the rest
            lines.append(f"- {label}: FAILED ({exc})")

    try:
        run(REPORTER)
        lines.append("- Report page: updated")
    except Exception as exc:
        lines.append(f"- Report page: FAILED ({exc})")

    sns.publish(
        TopicArn=TOPIC_ARN,
        Subject=f"CloudGuard report: {total} finding(s)",
        Message="CloudGuard daily scan\n\n" + "\n".join(lines),
    )
    return {"total": total}
