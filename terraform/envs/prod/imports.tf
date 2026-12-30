import {
  to = module.cloudguard.aws_dynamodb_table.findings
  id = "cloudguard-findings"
}

import {
  to = module.cloudguard.aws_s3_bucket.reports
  id = "cloudguard-reports-apsouth-01"
}

import {
  to = module.cloudguard.aws_s3_bucket_public_access_block.reports
  id = "cloudguard-reports-apsouth-01"
}

import {
  to = module.cloudguard.aws_s3_bucket_server_side_encryption_configuration.reports
  id = "cloudguard-reports-apsouth-01"
}

import {
  to = module.cloudguard.aws_sns_topic.alerts
  id = "arn:aws:sns:ap-south-1:${var.account_id}:cloudguard-alerts"
}

import {
  for_each = toset(["scanner", "orchestrator", "reporter", "autofix"])
  to       = module.cloudguard.aws_iam_role.lambda[each.key]
  id       = "cloudguard-${each.key}-role"
}

import {
  for_each = toset(["scanner", "orchestrator", "reporter", "autofix"])
  to       = module.cloudguard.aws_iam_policy.lambda[each.key]
  id       = "arn:aws:iam::${var.account_id}:policy/cloudguard-${each.key}-policy"
}

import {
  for_each = toset(["scanner", "orchestrator", "reporter", "autofix"])
  to       = module.cloudguard.aws_iam_role_policy_attachment.custom[each.key]
  id       = "cloudguard-${each.key}-role/arn:aws:iam::${var.account_id}:policy/cloudguard-${each.key}-policy"
}

import {
  for_each = toset(["scanner", "orchestrator", "reporter", "autofix"])
  to       = module.cloudguard.aws_iam_role_policy_attachment.basic[each.key]
  id       = "cloudguard-${each.key}-role/arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

import {
  for_each = toset(["cost-scanner", "security-scanner", "tag-auditor", "orchestrator", "reporter", "autofix"])
  to       = module.cloudguard.aws_lambda_function.this[each.key]
  id       = "cloudguard-${each.key}"
}

import {
  to = module.cloudguard.aws_cloudwatch_event_rule.sg_change
  id = "cloudguard-sg-change"
}

import {
  to = module.cloudguard.aws_cloudwatch_event_target.autofix
  id = "cloudguard-sg-change/Id046e5d38-82ec-4329-9154-8855550de607"
}

import {
  to = module.cloudguard.aws_s3_bucket.trail_logs[0]
  id = "aws-cloudtrail-logs-${var.account_id}-c096c7e0"
}

import {
  to = module.cloudguard.aws_s3_bucket_public_access_block.trail_logs[0]
  id = "aws-cloudtrail-logs-${var.account_id}-c096c7e0"
}

import {
  to = module.cloudguard.aws_s3_bucket_server_side_encryption_configuration.trail_logs[0]
  id = "aws-cloudtrail-logs-${var.account_id}-c096c7e0"
}

import {
  to = module.cloudguard.aws_s3_bucket_policy.trail_logs[0]
  id = "aws-cloudtrail-logs-${var.account_id}-c096c7e0"
}

import {
  to = module.cloudguard.aws_cloudtrail.this[0]
  id = "arn:aws:cloudtrail:ap-south-1:${var.account_id}:trail/cloudguard-trail"
}

import {
  to = module.cloudguard.aws_scheduler_schedule.daily_scan
  id = "default/cloudguard-daily-scan"
}
