module "cloudguard" {
  source      = "../../modules/cloudguard"
  environment = "prod"
  name_prefix = "cloudguard"
}
