# CloudGuard: resource inventory (Terraform blueprint)

Region: `ap-south-1` (Mumbai). Account ID shown as `<ACCOUNT_ID>`.
Manual build completed Dec 2026. This list is the blueprint for the Terraform rebuild.

## Architecture in one line
EventBridge Scheduler (daily 8 AM IST) -> orchestrator Lambda -> 3 scanner Lambdas -> DynamoDB findings -> reporter Lambda -> S3 report + SNS email. Separate real-time path: CloudTrail trail -> EventBridge rule -> autofix Lambda (dry-run by default, tag-gated).

## 1. DynamoDB
| Item | Value |
|---|---|
| Table | `cloudguard-findings` |
| Partition key | `resource_id` (String) |
| Sort key | `detected_at` (String, ISO 8601 UTC) |
| Capacity | Provisioned, 5 RCU / 5 WCU, auto scaling off (inside the always-free allowance) |
| Encryption | Default (owned by Amazon DynamoDB) |

## 2. IAM (customer-managed policies and roles)
All roles also attach `AWSLambdaBasicExecutionRole`. Trust policy: `lambda.amazonaws.com`.

| Role | Policy | Permissions |
|---|---|---|
| `cloudguard-scanner-role` | `cloudguard-scanner-policy` | `ec2:Describe*` (Volumes, Snapshots, Instances, Addresses, SecurityGroups); `dynamodb:PutItem` on the findings table |
| `cloudguard-orchestrator-role` | `cloudguard-orchestrator-policy` | `lambda:InvokeFunction` on the scanners and reporter; `sns:Publish` on `cloudguard-alerts` |
| `cloudguard-reporter-role` | `cloudguard-reporter-policy` | `dynamodb:Scan` on the findings table; `s3:PutObject` on the reports bucket |
| `cloudguard-autofix-role` | `cloudguard-autofix-policy` | `ec2:DescribeSecurityGroups`; `ec2:RevokeSecurityGroupIngress` only when `ec2:ResourceTag/AutoFix = true`; `dynamodb:PutItem`; `sns:Publish` |
| `Amazon_EventBridge_Scheduler_LAMBDA_*` | auto-created | Lets Scheduler invoke the orchestrator |

## 3. Lambda functions (Python 3.13, 128 MB)
| Function | Role | Timeout | Environment variables |
|---|---|---|---|
| `cloudguard-cost-scanner` | scanner | 30 s | `TABLE_NAME` |
| `cloudguard-security-scanner` | scanner | 30 s | `TABLE_NAME` |
| `cloudguard-tag-auditor` | scanner | 30 s | `TABLE_NAME`, `REQUIRED_TAGS=Owner` |
| `cloudguard-orchestrator` | orchestrator | 60 s | `TOPIC_ARN` |
| `cloudguard-reporter` | reporter | 30 s | `TABLE_NAME`, `BUCKET_NAME` |
| `cloudguard-autofix` | autofix | 30 s | `TABLE_NAME`, `TOPIC_ARN`, `DRY_RUN=true` |

## 4. Messaging and scheduling
- SNS topic `cloudguard-alerts` (Standard), one confirmed email subscription.
- EventBridge Scheduler `cloudguard-daily-scan`: `cron(0 8 * * ? *)`, time zone `Asia/Calcutta`, flexible window off, target `cloudguard-orchestrator`, payload `{}`.
- EventBridge rule `cloudguard-sg-change` (default bus), target `cloudguard-autofix`, pattern:
```json
{
  "source": ["aws.ec2"],
  "detail-type": ["AWS API Call via CloudTrail"],
  "detail": {
    "eventSource": ["ec2.amazonaws.com"],
    "eventName": ["AuthorizeSecurityGroupIngress"]
  }
}
```

## 5. Storage and audit
- S3 `cloudguard-reports-apsouth-01`: Block Public Access on, SSE-S3. Objects: `index.html`, `report.json`, `history/YYYY-MM-DD.json`.
- CloudTrail `cloudguard-trail`: multi-region, management events, Write only, no KMS, no CloudWatch Logs, no data events, no Insights. Logs go to an auto-created `aws-cloudtrail-logs-<ACCOUNT_ID>-<suffix>` bucket.
- Budget: monthly, $1 (account-level).

## 6. Test resources (not part of the platform; recreate for demos)
- EBS volume 1 GiB gp3, `ap-south-1a`, `Name=cloudguard-test-orphan` (unattached on purpose).
- Security group `cloudguard-test-open-ssh`: SSH open to `0.0.0.0/0`, no `AutoFix` tag.
- Security group `cloudguard-test-autofix`: tag `AutoFix=true`, used to demo auto-revoke.

## 7. Deferred
- CloudFront distribution with Origin Access Control in front of the reports bucket (needs AWS account verification first).

## Lessons learned
1. **Region mix-up:** a Lambda created in us-east-1 got `AccessDenied` on a Mumbai table. The error contained the exact ARN and region; fix was to recreate it in the right region.
2. **Dedupe bug:** the reporter keyed findings by `resource_id` only, so two finding types on one resource collapsed into one. Fix: key by `(resource_id, finding_type)`.
3. **CloudTrail dependency:** EventBridge rules for API-call events need an active CloudTrail trail. Event history alone is not enough (`MatchedEvents` stayed empty).
4. **Duplicate trails:** a second multi-region trail is billed for a second copy of management events, so the extra trail and its bucket were deleted.
5. **Safe automation:** dry-run default, tag gate in code, and a tag condition in IAM, so a bug cannot touch untagged resources.
