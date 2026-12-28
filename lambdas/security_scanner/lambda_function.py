import os
from datetime import datetime, timezone

import boto3

ec2 = boto3.client("ec2")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])

RISKY_PORTS = {22: "SSH", 3389: "RDP"}


def open_to_world(rule):
    v4 = any(r.get("CidrIp") == "0.0.0.0/0" for r in rule.get("IpRanges", []))
    v6 = any(r.get("CidrIpv6") == "::/0" for r in rule.get("Ipv6Ranges", []))
    return v4 or v6


def lambda_handler(event, context):
    now = datetime.now(timezone.utc).isoformat()
    findings = 0

    pages = ec2.get_paginator("describe_security_groups").paginate()
    for page in pages:
        for sg in page["SecurityGroups"]:
            for rule in sg.get("IpPermissions", []):
                if not open_to_world(rule):
                    continue

                if rule.get("IpProtocol") == "-1":
                    risk, severity = "ALL-TRAFFIC", "critical"
                else:
                    low = rule.get("FromPort")
                    high = rule.get("ToPort")
                    hits = [
                        name for port, name in RISKY_PORTS.items()
                        if low is not None and low <= port <= high
                    ]
                    if not hits:
                        continue
                    risk, severity = "/".join(hits), "high"

                table.put_item(
                    Item={
                        "resource_id": f"{sg['GroupId']}#{risk}",
                        "detected_at": now,
                        "finding_type": "open_security_group",
                        "category": "security",
                        "severity": severity,
                        "details": (
                            f"Security group {sg['GroupName']} allows {risk} "
                            f"from the whole internet (0.0.0.0/0)"
                        ),
                    }
                )
                findings += 1

    print(f"Scan complete. Findings: {findings}")
    return {"findings": findings}