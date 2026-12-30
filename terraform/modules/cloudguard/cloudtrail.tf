locals {
  trail_name   = "${local.name_prefix}-trail"
  trail_bucket = "aws-cloudtrail-logs-${local.account_id}-${var.trail_bucket_suffix}"
  trail_arn    = "arn:aws:cloudtrail:${local.region}:${local.account_id}:trail/${local.trail_name}"
}

resource "aws_s3_bucket" "trail_logs" {
  count         = var.enable_trail ? 1 : 0
  bucket        = local.trail_bucket
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "trail_logs" {
  count                   = var.enable_trail ? 1 : 0
  bucket                  = aws_s3_bucket.trail_logs[0].id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "trail_logs" {
  count  = var.enable_trail ? 1 : 0
  bucket = aws_s3_bucket.trail_logs[0].id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_policy" "trail_logs" {
  count  = var.enable_trail ? 1 : 0
  bucket = aws_s3_bucket.trail_logs[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AWSCloudTrailAclCheck20150319-276ecf02-c063-43b0-b236-b26e2b7c2e44"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:GetBucketAcl"
        Resource  = "arn:aws:s3:::${local.trail_bucket}"
        Condition = {
          StringEquals = { "AWS:SourceArn" = local.trail_arn }
        }
      },
      {
        Sid       = "AWSCloudTrailWrite20150319-e9bef7fb-36f6-43c0-bd24-5230064755e8"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:PutObject"
        Resource  = "arn:aws:s3:::${local.trail_bucket}/AWSLogs/${local.account_id}/*"
        Condition = {
          StringEquals = {
            "AWS:SourceArn" = local.trail_arn
            "s3:x-amz-acl"  = "bucket-owner-full-control"
          }
        }
      },
    ]
  })
}

resource "aws_cloudtrail" "this" {
  count                         = var.enable_trail ? 1 : 0
  name                          = local.trail_name
  s3_bucket_name                = aws_s3_bucket.trail_logs[0].id
  include_global_service_events = true
  is_multi_region_trail         = true
  enable_log_file_validation    = false

  advanced_event_selector {
    name = "Management events selector"

    field_selector {
      field  = "eventCategory"
      equals = ["Management"]
    }

    field_selector {
      field  = "readOnly"
      equals = ["false"]
    }
  }

  depends_on = [aws_s3_bucket_policy.trail_logs]
}
