variable "name_prefix" {
  type        = string
  description = "Prefix applied to the cluster name and DNS prefix."
}

variable "location" {
  type        = string
  description = "Azure region for the cluster."
}

variable "resource_group_name" {
  type        = string
  description = "Name of the (already-existing) resource group to create the cluster in."
}

variable "subnet_id" {
  type        = string
  description = "Resource ID of the subnet the default node pool joins."
}

variable "node_count" {
  type        = number
  description = "Number of nodes in the default node pool. Keep small for cost control."
  default     = 1

  validation {
    condition     = var.node_count >= 1 && var.node_count <= 5
    error_message = "node_count must be between 1 and 5 for the cost-conscious dev footprint."
  }
}

variable "node_size" {
  type        = string
  description = "VM size for the default node pool. Defaults to a small, low-cost SKU."
  default     = "Standard_B2s"
}

variable "kubernetes_version" {
  type        = string
  description = "Kubernetes version. Null lets Azure pick the current default."
  default     = null
}

variable "tags" {
  type        = map(string)
  description = "Tags applied to the cluster."
  default     = {}
}
