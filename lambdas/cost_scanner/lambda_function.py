import os
from datetime import datetime, timezone

import boto3

ec2 = boto3.client("ec2")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def lambda_handler(event, context):
    now = datetime.now(timezone.utc).isoformat()
    findings = 0

    paginator = ec2.get_paginator("describe_volumes")
    pages = paginator.paginate(
        Filters=[{"Name": "status", "Values": ["available"]}]
    )

    for page in pages:
        for vol in page["Volumes"]:
            table.put_item(
                Item={
                    "resource_id": vol["VolumeId"],
                    "detected_at": now,
                    "finding_type": "unattached_ebs",
                    "category": "cost",
                    "severity": "medium",
                    "size_gib": vol["Size"],
                    "details": (
                        f"{vol['Size']} GiB {vol['VolumeType']} volume in "
                        f"{vol['AvailabilityZone']} is not attached to any instance"
                    ),
                }
            )
            findings += 1

    print(f"Scan complete. Findings: {findings}")
    return {"findings": findings}