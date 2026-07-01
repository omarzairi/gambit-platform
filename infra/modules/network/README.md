# Terraform Module — Network

Creates the Azure networking foundation for an AKS cluster:

- a **virtual network** (`azurerm_virtual_network`),
- an **AKS node subnet** (`azurerm_subnet`),
- a **network security group** associated with that subnet (`azurerm_network_security_group`).

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `name_prefix` | string | — | Prefix for resource names. |
| `location` | string | — | Azure region. |
| `resource_group_name` | string | — | Existing resource group to create resources in. |
| `vnet_address_space` | list(string) | `["10.0.0.0/16"]` | VNet address space. |
| `aks_subnet_address_prefixes` | list(string) | `["10.0.1.0/24"]` | AKS subnet prefixes. |
| `tags` | map(string) | `{}` | Tags applied to all resources. |

## Outputs

| Name | Description |
|------|-------------|
| `vnet_id` | VNet resource ID. |
| `vnet_name` | VNet name. |
| `aks_subnet_id` | AKS subnet resource ID (pass to the `aks` module). |
| `nsg_id` | NSG resource ID. |
