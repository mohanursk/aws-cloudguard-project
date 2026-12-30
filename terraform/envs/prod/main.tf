module "cloudguard" {
  source      = "../../modules/cloudguard"
  environment = "prod"
  name_prefix = "cloudguard"

  enable_trail        = true
  trail_bucket_suffix = "c096c7e0"
}
