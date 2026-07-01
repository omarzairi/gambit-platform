# Dev environment: creates a resource group and composes the shared modules
# (network -> aks -> iam) into a minimal, cost-conscious Azure footprint.

resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

module "network" {
  source = "../../modules/network"

  name_prefix                 = var.name_prefix
  location                    = var.location
  resource_group_name         = azurerm_resource_group.this.name
  vnet_address_space          = var.vnet_address_space
  aks_subnet_address_prefixes = var.aks_subnet_address_prefixes
  tags                        = var.tags
}

module "aks" {
  source = "../../modules/aks"

  name_prefix         = var.name_prefix
  location            = var.location
  resource_group_name = azurerm_resource_group.this.name
  subnet_id           = module.network.aks_subnet_id
  node_count          = var.node_count
  node_size           = var.node_size
  tags                = var.tags
}

module "iam" {
  source = "../../modules/iam"

  name_prefix           = var.name_prefix
  location              = var.location
  resource_group_name   = azurerm_resource_group.this.name
  role_assignment_scope = azurerm_resource_group.this.id
  role_definition_name  = "Reader"
  tags                  = var.tags
}
