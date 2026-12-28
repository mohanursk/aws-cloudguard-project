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
  for_each = toset(["cost-scanner", "security-scanner", "tag-auditor", "orchestrator", "reporter", "autofix"])
  to       = module.cloudguard.aws_lambda_function.this[each.key]
  id       = "cloudguard-${each.key}"
}
