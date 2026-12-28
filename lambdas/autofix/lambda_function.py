import os
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

ec2 = boto3.client("ec2")
sns = boto3.client("sns")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
TOPIC_ARN = os.environ["TOPIC_ARN"]
DRY_RUN = os.environ.get("DRY_RUN", "true").lower() == "true"
RISKY_PORTS = {22: "SSH", 3389: "RDP"}


def items(block):
    return (block or {}).get("items", [])


def risky_rules(params):
    perms = items(params.get("ipPermissions"))
    if not perms and params.get("cidrIp"):
        perms = [{
            "ipProtocol": params.get("ipProtocol"),
            "fromPort": params.get("fromPort"),
            "toPort": params.get("toPort"),
            "ipRanges": {"items": [{"cidrIp": params["cidrIp"]}]},
        }]

    found = []
    for p in perms:
        v4 = [r["cidrIp"] for r in items(p.get("ipRanges")) if r.get("cidrIp") == "0.0.0.0/0"]
        v6 = [r["cidrIpv6"] for r in items(p.get("ipv6Ranges")) if r.get("cidrIpv6") == "::/0"]
        if not (v4 or v6):
            continue

        proto = str(p.get("ipProtocol"))
        low, high = p.get("fromPort"), p.get("toPort")
        if proto == "-1":
            label = "ALL-TRAFFIC"
        else:
            hits = [
                name for port, name in RISKY_PORTS.items()
                if low is not None and high is not None and low <= port <= high
            ]
            if not hits:
                continue
            label = "/".join(hits)

        revoke = {"IpProtocol": proto}
        if proto != "-1":
            revoke["FromPort"] = low
            revoke["ToPort"] = high
        if v4:
            revoke["IpRanges"] = [{"CidrIp": c} for c in v4]
        if v6:
            revoke["Ipv6Ranges"] = [{"CidrIpv6": c} for c in v6]
        found.append((revoke, label))
    return found


def has_autofix_tag(group_id):
    sg = ec2.describe_security_groups(GroupIds=[group_id])["SecurityGroups"][0]
    return any(
        t["Key"] == "AutoFix" and t["Value"].lower() == "true"
        for t in sg.get("Tags", [])
    )


def lambda_handler(event, context):
    detail = event["detail"]
    params = detail.get("requestParameters") or {}
    group_id = params.get("groupId")
    actor = detail.get("userIdentity", {}).get("arn", "unknown")
    if not group_id:
        return {"status": "ignored"}

    rules = risky_rules(params)
    if not rules:
        return {"status": "no risky rule"}

    tagged = has_autofix_tag(group_id)
    now = datetime.now(timezone.utc).isoformat()
    results = []

    for revoke, label in rules:
        if tagged and not DRY_RUN:
            try:
                ec2.revoke_security_group_ingress(GroupId=group_id, IpPermissions=[revoke])
                action = "REVOKED"
            except ClientError as exc:
                action = f"REVOKE FAILED ({exc.response['Error']['Code']})"
        elif tagged:
            action = "DRY-RUN (would revoke)"
        else:
            action = "ALERT ONLY (group not tagged AutoFix=true)"

        table.put_item(
            Item={
                "resource_id": f"{group_id}#{label}",
                "detected_at": now,
                "finding_type": "realtime_open_security_group",
                "category": "security",
                "severity": "high",
                "details": f"{actor} opened {label} to the internet on {group_id}. Action: {action}",
            }
        )
        results.append(f"{label}: {action}")

    sns.publish(
        TopicArn=TOPIC_ARN,
        Subject=f"CloudGuard ALERT: risky rule on {group_id}",
        Message=(
            f"Security group: {group_id}\nChanged by: {actor}\n"
            + "\n".join(f"- {r}" for r in results)
        ),
    )
    print(results)
    return {"status": "handled", "results": results}