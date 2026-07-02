# Cost-conscious AKS cluster (vision §9): small node pool, system-assigned
# managed identity (the agent never holds cluster credentials directly), and
# kubenet networking to keep subnet IP usage low for a dev footprint.
resource "azurerm_kubernetes_cluster" "this" {
  name                = "${var.name_prefix}-aks"
  location            = var.location
  resource_group_name = var.resource_group_name
  dns_prefix          = "${var.name_prefix}-aks"
  kubernetes_version  = var.kubernetes_version
  tags                = var.tags

  default_node_pool {
    name           = "default"
    node_count     = var.node_count
    vm_size        = var.node_size
    vnet_subnet_id = var.subnet_id
  }

  identity {
    type = "SystemAssigned"
  }

  # Security baselines flagged by the trivy config scan (AZU-0042 / AZU-0043).
  role_based_access_control_enabled = true

  network_profile {
    network_plugin = "kubenet"
    # calico works with kubenet (azure network policy requires azure CNI)
    network_policy = "calico"
  }
}
