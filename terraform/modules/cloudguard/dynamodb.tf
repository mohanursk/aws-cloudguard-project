resource "aws_dynamodb_table" "findings" {
  name           = "${local.name_prefix}-findings"
  billing_mode   = "PROVISIONED"
  read_capacity  = 5
  write_capacity = 5
  hash_key       = "resource_id"
  range_key      = "detected_at"

  attribute {
    name = "resource_id"
    type = "S"
  }

  attribute {
    name = "detected_at"
    type = "S"
  }
}
