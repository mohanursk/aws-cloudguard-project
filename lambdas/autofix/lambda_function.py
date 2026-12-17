"""cloudguard-autofix: real-time response to AuthorizeSecurityGroupIngress.

Safety layers:
  1. DRY_RUN defaults to true (alert only).
  2. Code only revokes when the group is tagged AutoFix=true.
  3. IAM only allows RevokeSecurityGroupIngress on groups with that tag.
"""
import os
from datetime import datetime, timezone

import boto3

ec2 = boto3.client("ec2")
sns = boto3.client("sns")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])

TOPIC_ARN = os.environ["TOPIC_ARN"]
DRY_RUN = os.environ.get("DRY_RUN", "true").lower() == "true"
RISKY = {22: "SSH", 3389: "RDP"}


def risky_rules(permissions):
    """Return [(rule, label)] for rules open to the world on risky ports."""
    out = []
    for rule in permissions:
        world = any(r.get("CidrIp") == "0.0.0.0/0" for r in rule.get("IpRanges", [])) or \
                any(r.get("CidrIpv6") == "::/0" for r in rule.get("Ipv6Ranges", []))
        if not world:
            continue
        if rule.get("IpProtocol") == "-1":
            out.append((rule, "ALL-TRAFFIC"))
            continue
        lo, hi = rule.get("FromPort"), rule.get("ToPort")
        for port, name in RISKY.items():
            if lo is not None and hi is not None and lo <= port <= hi:
                out.append((rule, name))
    return out


def has_autofix_tag(group_id):
    sg = ec2.describe_security_groups(GroupIds=[group_id])["SecurityGroups"][0]
    return any(t["Key"] == "AutoFix" and t["Value"].lower() == "true" for t in sg.get("Tags", []))


def lambda_handler(event, context):
    detail = event.get("detail", {})
    params = detail.get("requestParameters") or {}
    group_id = params.get("groupId")
    items = (params.get("ipPermissions") or {}).get("items", [])
    actor = detail.get("userIdentity", {}).get("arn", "unknown")

    # Normalise CloudTrail's camelCase shape into the EC2 API shape.
    permissions = []
    for i in items:
        permissions.append({
            "IpProtocol": i.get("ipProtocol"),
            "FromPort": i.get("fromPort"),
            "ToPort": i.get("toPort"),
            "IpRanges": [{"CidrIp": r.get("cidrIp")} for r in (i.get("ipRanges") or {}).get("items", [])],
            "Ipv6Ranges": [{"CidrIpv6": r.get("cidrIpv6")} for r in (i.get("ipv6Ranges") or {}).get("items", [])],
        })

    risky = risky_rules(permissions)
    if not group_id or not risky:
        return {"action": "ignored"}

    tagged = has_autofix_tag(group_id)
    results = []
    for rule, label in risky:
        if DRY_RUN:
            status = "DRY-RUN (no change made)"
        elif not tagged:
            status = "NOT REVOKED (group is not tagged AutoFix=true)"
        else:
            ec2.revoke_security_group_ingress(GroupId=group_id, IpPermissions=[rule])
            status = "REVOKED"
        results.append(f"{label}: {status}")

        table.put_item(Item={
            "resource_id": f"{group_id}#{label}",
            "detected_at": datetime.now(timezone.utc).isoformat(),
            "finding_type": "realtime_open_security_group",
            "category": "security",
            "severity": "HIGH",
            "detail": f"{label} opened to the internet by {actor}: {status}",
        })

    sns.publish(
        TopicArn=TOPIC_ARN,
        Subject="CloudGuard ALERT: security group opened to the internet",
        Message=f"Group: {group_id}\nBy: {actor}\n" + "\n".join(results),
    )
    return {"action": "alerted", "results": results}
