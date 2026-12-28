data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  roles             = toset(["scanner", "orchestrator", "reporter", "autofix"])
  account_id        = data.aws_caller_identity.current.account_id
  region            = data.aws_region.current.region
  lambda_arn_prefix = "arn:aws:lambda:${local.region}:${local.account_id}:function:${local.name_prefix}"

  # One least-privilege policy per function role
  policies = {
    scanner = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Sid    = "ReadEC2"
          Effect = "Allow"
          Action = [
            "ec2:DescribeVolumes",
            "ec2:DescribeSnapshots",
            "ec2:DescribeInstances",
            "ec2:DescribeAddresses",
            "ec2:DescribeSecurityGroups",
          ]
          Resource = "*"
        },
        {
          Sid      = "WriteFindings"
          Effect   = "Allow"
          Action   = "dynamodb:PutItem"
          Resource = aws_dynamodb_table.findings.arn
        },
      ]
    })

    orchestrator = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Sid    = "InvokeScanners"
          Effect = "Allow"
          Action = "lambda:InvokeFunction"
          Resource = [
            "${local.lambda_arn_prefix}-cost-scanner",
            "${local.lambda_arn_prefix}-security-scanner",
            "${local.lambda_arn_prefix}-tag-auditor",
            "${local.lambda_arn_prefix}-reporter",
          ]
        },
        {
          Sid      = "SendSummary"
          Effect   = "Allow"
          Action   = "sns:Publish"
          Resource = aws_sns_topic.alerts.arn
        },
      ]
    })

    reporter = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Sid      = "ReadFindings"
          Effect   = "Allow"
          Action   = "dynamodb:Scan"
          Resource = aws_dynamodb_table.findings.arn
        },
        {
          Sid      = "WriteReports"
          Effect   = "Allow"
          Action   = "s3:PutObject"
          Resource = "${aws_s3_bucket.reports.arn}/*"
        },
      ]
    })

    autofix = jsonencode({
      Version = "2012-10-17"
      Statement = [
        {
          Sid      = "Inspect"
          Effect   = "Allow"
          Action   = "ec2:DescribeSecurityGroups"
          Resource = "*"
        },
        {
          Sid      = "FixOnlyTagged"
          Effect   = "Allow"
          Action   = "ec2:RevokeSecurityGroupIngress"
          Resource = "arn:aws:ec2:${local.region}:${local.account_id}:security-group/*"
          Condition = {
            StringEquals = {
              "ec2:ResourceTag/AutoFix" = "true"
            }
          }
        },
        {
          Sid      = "WriteFinding"
          Effect   = "Allow"
          Action   = "dynamodb:PutItem"
          Resource = aws_dynamodb_table.findings.arn
        },
        {
          Sid      = "Alert"
          Effect   = "Allow"
          Action   = "sns:Publish"
          Resource = aws_sns_topic.alerts.arn
        },
      ]
    })
  }
}

resource "aws_iam_role" "lambda" {
  description = "Allows Lambda functions to call AWS services on your behalf."
  for_each    = local.roles
  name        = "${local.name_prefix}-${each.key}-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_policy" "lambda" {
  for_each = local.roles
  name     = "${local.name_prefix}-${each.key}-policy"
  policy   = local.policies[each.key]
}

resource "aws_iam_role_policy_attachment" "custom" {
  for_each   = local.roles
  role       = aws_iam_role.lambda[each.key].name
  policy_arn = aws_iam_policy.lambda[each.key].arn
}

resource "aws_iam_role_policy_attachment" "basic" {
  for_each   = local.roles
  role       = aws_iam_role.lambda[each.key].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}
