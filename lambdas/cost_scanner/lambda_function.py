"""cloudguard-cost-scanner: finds unattached (billable) EBS volumes."""
import os
from datetime import datetime, timezone

import boto3

ec2 = boto3.client("ec2")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def lambda_handler(event, context):
    now = datetime.now(timezone.utc).isoformat()
    volumes = ec2.describe_volumes(
        Filters=[{"Name": "status", "Values": ["available"]}]
    )["Volumes"]

    for v in volumes:
        table.put_item(Item={
            "resource_id": v["VolumeId"],
            "detected_at": now,
            "finding_type": "unattached_ebs",
            "category": "cost",
            "severity": "MEDIUM",
            "detail": f"Unattached EBS volume, {v['Size']} GiB ({v['VolumeType']})",
        })

    return {"scanner": "cost", "findings": len(volumes)}
