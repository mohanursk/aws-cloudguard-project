import os
from datetime import datetime, timezone

import boto3

ec2 = boto3.client("ec2")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
REQUIRED = [t.strip() for t in os.environ.get("REQUIRED_TAGS", "Owner").split(",")]


def check(kind, resource_id, tags, now):
    present = {t["Key"] for t in (tags or [])}
    missing = [t for t in REQUIRED if t not in present]
    if not missing:
        return 0
    table.put_item(
        Item={
            "resource_id": resource_id,
            "detected_at": now,
            "finding_type": "missing_tags",
            "category": "governance",
            "severity": "low",
            "details": f"{kind} is missing required tags: {', '.join(missing)}",
        }
    )
    return 1


def lambda_handler(event, context):
    now = datetime.now(timezone.utc).isoformat()
    findings = 0

    for page in ec2.get_paginator("describe_volumes").paginate():
        for vol in page["Volumes"]:
            findings += check("EBS volume", vol["VolumeId"], vol.get("Tags"), now)

    for page in ec2.get_paginator("describe_instances").paginate():
        for res in page["Reservations"]:
            for inst in res["Instances"]:
                if inst["State"]["Name"] == "terminated":
                    continue
                findings += check("EC2 instance", inst["InstanceId"], inst.get("Tags"), now)

    for page in ec2.get_paginator("describe_security_groups").paginate():
        for sg in page["SecurityGroups"]:
            if sg["GroupName"] == "default":
                continue
            findings += check("Security group", sg["GroupId"], sg.get("Tags"), now)

    print(f"Scan complete. Findings: {findings}")
    return {"findings": findings}