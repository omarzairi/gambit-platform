output "resource_group_name" {
  description = "Resource group holding the dev environment."
  value       = azurerm_resource_group.this.name
}

output "cluster_name" {
  description = "AKS cluster name."
  value       = module.aks.cluster_name
}

output "get_credentials_command" {
  description = "Command to fetch kubeconfig for the cluster."
  value       = module.aks.get_credentials_command
}

output "kube_config_raw" {
  description = "Raw kubeconfig (sensitive)."
  value       = module.aks.kube_config_raw
  sensitive   = true
}

output "identity_client_id" {
  description = "Client ID of the user-assigned managed identity."
  value       = module.iam.client_id
}
