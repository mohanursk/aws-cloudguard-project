variable "environment" {
  description = "Environment name: sandbox, uat or prod"
  type        = string
}

variable "name_prefix" {
  description = "Override the resource name prefix (used to match existing names)"
  type        = string
  default     = null
}
