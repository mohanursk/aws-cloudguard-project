locals {
  name_prefix = coalesce(var.name_prefix, "cloudguard-${var.environment}")
}
