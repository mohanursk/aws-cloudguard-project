output "name_prefix" {
  description = "Prefix used for every resource name in this environment"
  value       = local.name_prefix
}

output "findings_table_name" {
  value = aws_dynamodb_table.findings.name
}

output "findings_table_arn" {
  value = aws_dynamodb_table.findings.arn
}
