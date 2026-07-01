# All variables have defaults so `terraform validate` (and a default plan) work
# out of the box. Override via dev.tfvars or TF_VAR_* env vars.

variable "name_prefix" {
  type        = string
  description = "Prefix applied to all resource names in this environment."
  default     = "gambit-dev"
}

variable "location" {
  type        = string
  description = "Azure region. Injected via TF_VAR_location from .env, or set here."
  default     = "eastus"
}

variable "resource_group_name" {
  type        = string
  description = "Resource group created for this environment."
  default     = "gambit-dev-rg"
}

variable "node_count" {
  type        = number
  description = "AKS node count (kept minimal for cost)."
  default     = 1
}

variable "node_size" {
  type        = string
  description = "AKS node VM size."
  default     = "Standard_B2s"
}

variable "vnet_address_space" {
  type        = list(string)
  description = "VNet address space."
  default     = ["10.0.0.0/16"]
}

variable "aks_subnet_address_prefixes" {
  type        = list(string)
  description = "AKS subnet prefixes."
  default     = ["10.0.1.0/24"]
}

variable "tags" {
  type        = map(string)
  description = "Tags applied to all resources."
  default = {
    project     = "gambit"
    environment = "dev"
    managed_by  = "terraform"
  }
}
