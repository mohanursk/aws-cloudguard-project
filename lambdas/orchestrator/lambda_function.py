import json
import os

import boto3

lam = boto3.client("lambda")
sns = boto3.client("sns")

PREFIX = os.environ.get("NAME_PREFIX", "cloudguard")
REPORTER = f"{PREFIX}-reporter"
SCANNERS = [
    ("Cost: unattached EBS volumes", f"{PREFIX}-cost-scanner"),
    ("Security: open security groups", f"{PREFIX}-security-scanner"),
    ("Governance: missing tags", f"{PREFIX}-tag-auditor"),
]


def run(function_name):
    resp = lam.invoke(FunctionName=function_name, InvocationType="RequestResponse")
    payload = json.loads(resp["Payload"].read())
    if "FunctionError" in resp:
        raise RuntimeError(payload)
    return payload


def lambda_handler(event, context):
    lines = []
    total = 0

    for label, function_name in SCANNERS:
        try:
            count = run(function_name)["findings"]
            total += count
            lines.append(f"- {label}: {count}")
        except Exception as exc:
            lines.append(f"- {label}: FAILED ({exc})")

    try:
        run(REPORTER)
        lines.append("- Report page: updated")
    except Exception as exc:
        lines.append(f"- Report page: FAILED ({exc})")

    message = (
        "CloudGuard scan summary\n\n"
        + "\n".join(lines)
        + f"\n\nFull details are stored in the DynamoDB table {PREFIX}-findings."
    )
    sns.publish(
        TopicArn=os.environ["TOPIC_ARN"],
        Subject=f"CloudGuard report: {total} finding(s)",
        Message=message,
    )
    print(message)
    return {"total": total}