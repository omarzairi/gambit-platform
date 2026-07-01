variable "name_prefix" {
  type        = string
  description = "Prefix applied to all network resource names."
}

variable "location" {
  type        = string
  description = "Azure region for the network resources."
}

variable "resource_group_name" {
  type        = string
  description = "Name of the (already-existing) resource group to create resources in."
}

variable "vnet_address_space" {
  type        = list(string)
  description = "Address space for the virtual network."
  default     = ["10.0.0.0/16"]
}

variable "aks_subnet_address_prefixes" {
  type        = list(string)
  description = "Address prefixes for the AKS node subnet."
  default     = ["10.0.1.0/24"]
}

variable "tags" {
  type        = map(string)
  description = "Tags applied to all resources."
  default     = {}
}
