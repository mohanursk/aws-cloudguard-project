"""cloudguard-security-scanner: finds security groups open to the world
on SSH (22), RDP (3389) or all traffic."""
import os
from datetime import datetime, timezone

import boto3

ec2 = boto3.client("ec2")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])

RISKY_PORTS = {22: "SSH", 3389: "RDP"}


def is_open_to_world(rule):
    v4 = any(r.get("CidrIp") == "0.0.0.0/0" for r in rule.get("IpRanges", []))
    v6 = any(r.get("CidrIpv6") == "::/0" for r in rule.get("Ipv6Ranges", []))
    return v4 or v6


def risk_for(rule):
    if rule.get("IpProtocol") == "-1":
        return "ALL-TRAFFIC"
    lo, hi = rule.get("FromPort"), rule.get("ToPort")
    if lo is None or hi is None:
        return None
    for port, name in RISKY_PORTS.items():
        if lo <= port <= hi:
            return name
    return None


def lambda_handler(event, context):
    now = datetime.now(timezone.utc).isoformat()
    count = 0

    for sg in ec2.describe_security_groups()["SecurityGroups"]:
        for rule in sg.get("IpPermissions", []):
            if not is_open_to_world(rule):
                continue
            risk = risk_for(rule)
            if not risk:
                continue
            table.put_item(Item={
                "resource_id": f"{sg['GroupId']}#{risk}",
                "detected_at": now,
                "finding_type": "open_security_group",
                "category": "security",
                "severity": "HIGH",
                "detail": f"{sg['GroupName']} allows {risk} from the whole internet",
            })
            count += 1

    return {"scanner": "security", "findings": count}
