"""cloudguard-tag-auditor: finds resources missing required tags (governance)."""
import os
from datetime import datetime, timezone

import boto3

ec2 = boto3.client("ec2")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])

REQUIRED_TAGS = [t.strip() for t in os.environ.get("REQUIRED_TAGS", "Owner").split(",") if t.strip()]


def missing_tags(tags):
    present = {t["Key"] for t in (tags or [])}
    return [t for t in REQUIRED_TAGS if t not in present]


def lambda_handler(event, context):
    now = datetime.now(timezone.utc).isoformat()
    found = []

    for v in ec2.describe_volumes()["Volumes"]:
        found.append((v["VolumeId"], "EBS volume", missing_tags(v.get("Tags"))))

    for r in ec2.describe_instances(
        Filters=[{"Name": "instance-state-name",
                  "Values": ["pending", "running", "stopping", "stopped"]}]
    )["Reservations"]:
        for i in r["Instances"]:
            found.append((i["InstanceId"], "EC2 instance", missing_tags(i.get("Tags"))))

    for sg in ec2.describe_security_groups()["SecurityGroups"]:
        if sg["GroupName"] != "default":
            found.append((sg["GroupId"], "Security group", missing_tags(sg.get("Tags"))))

    count = 0
    for rid, kind, missing in found:
        if not missing:
            continue
        table.put_item(Item={
            "resource_id": rid,
            "detected_at": now,
            "finding_type": "missing_tags",
            "category": "governance",
            "severity": "LOW",
            "detail": f"{kind} is missing tag(s): {', '.join(missing)}",
        })
        count += 1

    return {"scanner": "governance", "findings": count}
