module "cloudguard" {
  source       = "../../modules/cloudguard"
  environment  = "sandbox"
  dry_run      = "true"
  enable_trail = false
}

output "name_prefix" {
  value = module.cloudguard.name_prefix
}

output "reports_bucket_name" {
  value = module.cloudguard.reports_bucket_name
}

output "alerts_topic_arn" {
  value = module.cloudguard.alerts_topic_arn
}
