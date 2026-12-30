# CloudGuard

**A serverless AWS cost and security guardian.** Every morning it scans an AWS account for wasted spend, risky network rules and untagged resources, emails a summary and publishes a report page. When someone opens a dangerous security-group rule, it reacts within seconds.

![Python](https://img.shields.io/badge/Python-3.13-blue) ![AWS](https://img.shields.io/badge/AWS-Serverless-orange) ![Region](https://img.shields.io/badge/Region-ap--south--1-lightgrey) ![Phase 1](https://img.shields.io/badge/Phase%201-manual%20build%20complete-green) ![Phase 2](https://img.shields.io/badge/Phase%202-Terraform%20%2B%20CI%2FCD-yellow)

![Architecture](docs/architecture.png)

## Table of contents
1. [Problem](#problem)
2. [Features](#features)
3. [Tech stack](#tech-stack)
4. [How it works](#how-it-works)
5. [Design decisions](#design-decisions)
6. [Security model](#security-model)
7. [Results and evidence](#results-and-evidence)
8. [Cost](#cost)
9. [Troubleshooting log](#troubleshooting-log)
10. [Repository layout](#repository-layout)
11. [Roadmap](#roadmap)

## Problem
Cloud accounts quietly collect waste (orphaned disks), risk (SSH or RDP open to the world) and mess (untagged resources nobody owns). Checking by hand does not scale, and commercial tools are expensive for small teams. CloudGuard automates the checks and stays inside the AWS free tier.

## Features
| Capability | How |
|---|---|
| Cost scan | Finds unattached EBS volumes that are billed but unused |
| Security scan | Finds security groups open to `0.0.0.0/0` or `::/0` on SSH, RDP or all traffic |
| Governance scan | Finds volumes, instances and security groups missing the required `Owner` tag |
| Daily report | 08:00 IST: one summary email plus an HTML report page in S3 |
| Real-time response | A risky security-group change triggers an alert within seconds and can auto-revoke the rule |
| History | Every finding is stored with a UTC timestamp in DynamoDB, so trends can be queried |

## Tech stack
| Layer | Service |
|---|---|
| Compute | AWS Lambda (Python 3.13, 128 MB), six functions |
| Scheduling | EventBridge Scheduler (cron, `Asia/Calcutta`) |
| Event routing | CloudTrail + EventBridge rule |
| Storage | DynamoDB (findings history), S3 (report page, private) |
| Notifications | SNS email |
| Access control | IAM, one least-privilege customer-managed policy per function |
| Budget guard | AWS Budgets ($1 zero-spend alert) |

## How it works
**Daily path**
1. EventBridge Scheduler invokes the **orchestrator** at 08:00 IST.
2. The orchestrator runs three scanners (cost, security, tags), then the reporter. One failing scanner does not stop the others.
3. Scanners write findings to **DynamoDB** (`resource_id` + `detected_at`).
4. The **reporter** keeps the newest finding per `(resource_id, finding_type)` from the last 24 hours and writes `index.html`, `report.json` and a dated history file to S3.
5. **SNS** emails the summary.

**Real-time path**
1. Someone calls `AuthorizeSecurityGroupIngress`; **CloudTrail** records it.
2. An **EventBridge rule** matches the event and invokes the **autofix** Lambda.
3. Autofix checks for risky rules (SSH, RDP, all traffic open to the internet), writes a finding, emails an alert, and revokes the rule only when it is allowed to.

## Design decisions
| Decision | Why |
|---|---|
| Orchestrator pattern instead of chaining Lambdas | One place for ordering, error handling and the summary; scanners stay small and independently testable |
| DynamoDB with `detected_at` as sort key | Keeps full history instead of overwriting, so the same resource can be tracked over time |
| Dedupe by `(resource_id, finding_type)` in the reporter | The report shows the latest state without hiding different problems on one resource |
| Provisioned 5/5 capacity | Stays inside the always-free allowance and is predictable |
| Event-driven path next to the scheduled path | Daily scans are cheap and complete; real-time catches the dangerous change immediately |
| Private S3 bucket | The report is not public; a CloudFront front end with Origin Access Control is on the roadmap |

## Security model
Automatic remediation is risky if it is wrong, so autofix has three independent safety layers:
1. **Dry-run by default** (`DRY_RUN=true`): it only alerts.
2. **Tag gate in code:** it only revokes rules on groups tagged `AutoFix=true`.
3. **Tag gate in IAM:** the role can call `RevokeSecurityGroupIngress` only on resources with `ec2:ResourceTag/AutoFix = true`, so even a code bug cannot touch other groups.

Also: separate least-privilege roles per function, Block Public Access on the bucket, and no credentials anywhere in code or the repo.

## Results and evidence
All of this was tested end to end in a live AWS account.

| Check | Result |
|---|---|
| Scheduled scan at 08:00 IST | Summary emails received on consecutive days |
| Scanners | Detected an unattached volume, open SSH/RDP groups and untagged resources |
| Findings history | 37 items stored in DynamoDB across several scans |
| Real-time, dry-run | Alert email within seconds, no change made |
| Real-time, live | RDP rule on a tagged test group removed within seconds, "REVOKED" email received |

### Screenshots
**1. Daily summary email**
![Daily summary email](docs/screenshots/01-daily-summary-email.png)

**2. Report page published to S3**
![Report page](docs/screenshots/02-report-page.png)

**3. Findings history in DynamoDB**
![DynamoDB](docs/screenshots/03-dynamodb-findings.png)

**4. The six Lambda functions**
![Lambda functions](docs/screenshots/04-lambda-functions.png)

**5. Daily schedule (EventBridge Scheduler)**
![Schedule](docs/screenshots/05-daily-schedule.png)

**6. Real-time rule (EventBridge)**
![EventBridge rule](docs/screenshots/06-eventbridge-rule.png)

**7. CloudTrail trail feeding the rule**
![CloudTrail](docs/screenshots/07-cloudtrail-trail.png)

**8. Real-time alerts: dry-run alerts, then an actual revoke**
![Real-time alerts](docs/screenshots/08-realtime-alert-emails.png)

**9. Daily reports arriving over several days**
![Inbox history](docs/screenshots/09-inbox-history.png)

**10. Least-privilege policy for the autofix function (note the tag condition)**
![IAM policy](docs/screenshots/10-iam-autofix-policy.png)

## Cost
Runs on the AWS free tier: Lambda (always-free 1M requests a month), DynamoDB (5 RCU/WCU, inside the 25 free), S3 and SNS at tiny volume, and one CloudTrail trail (the first copy of management events is free). A $1 zero-spend budget alerts on any charge.

## Troubleshooting log
| Problem | Cause | Fix |
|---|---|---|
| `AccessDenied` on DynamoDB Scan | Lambda was created in us-east-1, table is in ap-south-1 | Recreated the function in the right region; the error message named the exact ARN |
| Report showed 3 findings instead of 4 | Dedupe keyed on `resource_id` only, merging two finding types on one volume | Key on `(resource_id, finding_type)` |
| Real-time rule never matched | EventBridge API-call events need an active CloudTrail trail; Event history alone is not enough | Created a multi-region management-events trail |
| Duplicate trail and bucket | A second trail is billed for a second copy of events | Deleted the extra trail and its bucket |
| Repo code differed from the deployed Lambdas | The repo copies had been rewritten by hand | Downloaded the deployed code and made it the source of truth |
| Sandbox would have called prod functions | Function names were hard-coded in the orchestrator | Read a `NAME_PREFIX` environment variable, set by Terraform |

## Repository layout
```
lambdas/        six Python functions (cost_scanner, security_scanner, tag_auditor,
                orchestrator, reporter, autofix)
docs/           architecture diagram and screenshots
notes/          full resource inventory (the Terraform blueprint)
terraform/      one reusable module plus a folder per environment (prod, sandbox)
```

## Infrastructure as code
The whole system is defined in Terraform (remote state in a versioned S3 bucket, one state file per environment):
- `terraform/modules/cloudguard` holds every resource once: DynamoDB, S3, SNS, IAM, six Lambdas, EventBridge, the scheduler and the CloudTrail trail.
- `terraform/envs/prod` and `terraform/envs/sandbox` call that module with different settings (names, `DRY_RUN`, whether to create the trail).
- **How prod was adopted:** the console-built resources were imported one service at a time, and the code was adjusted until `terraform plan` showed no changes. Then everything was destroyed and rebuilt from code alone to prove the code is complete.
- Sandbox is a second copy built from the same module, with no code changes between environments.

## Roadmap
- [x] **Phase 1:** manual build in the console, tested end to end
- [x] **Phase 2a: Terraform:** imported the live resources, rebuilt prod from code alone, and deployed an identical sandbox from the same module
- [ ] **Phase 2b: CI/CD:** GitHub Actions with fmt, validate, tflint, plan on pull request, apply with approval, and OIDC
- [ ] CloudFront in front of the report page (pending AWS account verification)
- [ ] More checks: unused Elastic IPs, old snapshots, public S3 buckets

## About this project
I built CloudGuard to learn AWS hands-on while moving into a senior cloud role. I used Claude as a pair programmer for guidance and code, then deployed, tested and debugged everything myself in my own AWS account.
