locals {
  functions = {
    "cost-scanner" = {
      dir     = "cost_scanner"
      role    = "scanner"
      timeout = 30
      env     = tomap({ TABLE_NAME = aws_dynamodb_table.findings.name })
    }
    "security-scanner" = {
      dir     = "security_scanner"
      role    = "scanner"
      timeout = 30
      env     = tomap({ TABLE_NAME = aws_dynamodb_table.findings.name })
    }
    "tag-auditor" = {
      dir     = "tag_auditor"
      role    = "scanner"
      timeout = 30
      env = tomap({
        TABLE_NAME    = aws_dynamodb_table.findings.name
        REQUIRED_TAGS = "Owner"
      })
    }
    "orchestrator" = {
      dir     = "orchestrator"
      role    = "orchestrator"
      timeout = 60
      env = tomap({
        TOPIC_ARN   = aws_sns_topic.alerts.arn
        NAME_PREFIX = local.name_prefix
      })
    }
    "reporter" = {
      dir     = "reporter"
      role    = "reporter"
      timeout = 30
      env = tomap({
        TABLE_NAME  = aws_dynamodb_table.findings.name
        BUCKET_NAME = aws_s3_bucket.reports.id
      })
    }
    "autofix" = {
      dir     = "autofix"
      role    = "autofix"
      timeout = 30
      env = tomap({
        DRY_RUN    = var.dry_run
        TABLE_NAME = aws_dynamodb_table.findings.name
        TOPIC_ARN  = aws_sns_topic.alerts.arn
      })
    }
  }
}

data "archive_file" "code" {
  for_each    = local.functions
  type        = "zip"
  source_file = "${path.module}/../../../lambdas/${each.value.dir}/lambda_function.py"
  output_path = "${path.module}/.build/${each.key}.zip"
}

resource "aws_lambda_function" "this" {
  for_each = local.functions

  function_name = "${local.name_prefix}-${each.key}"
  role          = aws_iam_role.lambda[each.value.role].arn
  runtime       = "python3.13"
  handler       = "lambda_function.lambda_handler"
  timeout       = each.value.timeout
  memory_size   = 128
  architectures = ["x86_64"]

  filename         = data.archive_file.code[each.key].output_path
  source_code_hash = data.archive_file.code[each.key].output_base64sha256

  environment {
    variables = each.value.env
  }
}
