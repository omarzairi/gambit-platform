output "cluster_name" {
  description = "Name of the AKS cluster."
  value       = azurerm_kubernetes_cluster.this.name
}

output "cluster_id" {
  description = "Resource ID of the AKS cluster."
  value       = azurerm_kubernetes_cluster.this.id
}

output "node_resource_group" {
  description = "Auto-generated resource group holding the cluster's node resources."
  value       = azurerm_kubernetes_cluster.this.node_resource_group
}

output "host" {
  description = "Kubernetes API server endpoint."
  value       = azurerm_kubernetes_cluster.this.kube_config[0].host
  sensitive   = true
}

output "kube_config_raw" {
  description = "Raw kubeconfig for the cluster. Sensitive — do not log or commit."
  value       = azurerm_kubernetes_cluster.this.kube_config_raw
  sensitive   = true
}

output "get_credentials_command" {
  description = "Convenience command to fetch kubeconfig via the Azure CLI."
  value       = "az aks get-credentials --resource-group ${var.resource_group_name} --name ${azurerm_kubernetes_cluster.this.name}"
}
