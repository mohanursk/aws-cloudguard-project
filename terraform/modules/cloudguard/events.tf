resource "aws_cloudwatch_event_rule" "sg_change" {
  name = "${local.name_prefix}-sg-change"

  event_pattern = jsonencode({
    source        = ["aws.ec2"]
    "detail-type" = ["AWS API Call via CloudTrail"]
    detail = {
      eventSource = ["ec2.amazonaws.com"]
      eventName   = ["AuthorizeSecurityGroupIngress"]
    }
  })
}

resource "aws_lambda_permission" "events_invoke_autofix" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.this["autofix"].function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.sg_change.arn
}

resource "aws_cloudwatch_event_target" "autofix" {
  rule = aws_cloudwatch_event_rule.sg_change.name
  arn  = aws_lambda_function.this["autofix"].arn

  depends_on = [aws_lambda_permission.events_invoke_autofix]
}
