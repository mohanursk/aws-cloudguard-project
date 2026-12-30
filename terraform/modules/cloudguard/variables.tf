variable "environment" {
  description = "Environment name: sandbox, uat or prod"
  type        = string
}

variable "name_prefix" {
  description = "Override the resource name prefix (used to match existing names)"
  type        = string
  default     = null
}

variable "dry_run" {
  description = "Autofix only alerts while this is true. Keep it true unless testing the revoke path."
  type        = string
  default     = "true"
}

variable "enable_trail" {
  description = "Create the CloudTrail trail. Only one trail is free, so enable it in prod only."
  type        = bool
  default     = false
}

variable "trail_bucket_suffix" {
  description = "Suffix of the trail log bucket name (aws-cloudtrail-logs-<account>-<suffix>)"
  type        = string
  default     = ""
}
