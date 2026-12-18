module "cloudguard" {
  source      = "../../modules/cloudguard"
  environment = "sandbox"
}

output "name_prefix" {
  value = module.cloudguard.name_prefix
}
