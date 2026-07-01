variable "name_prefix" {
  type        = string
  description = "Prefix applied to the managed identity name."
}

variable "location" {
  type        = string
  description = "Azure region for the managed identity."
}

variable "resource_group_name" {
  type        = string
  description = "Name of the (already-existing) resource group."
}

variable "create_role_assignment" {
  type        = bool
  description = "Whether to create the example least-privilege role assignment."
  default     = true
}

variable "role_assignment_scope" {
  type        = string
  description = "Scope for the example role assignment (e.g. a resource group id). Null skips it."
  default     = null
}

variable "role_definition_name" {
  type        = string
  description = "Built-in role for the example assignment. Defaults to a read-only role."
  default     = "Reader"
}

variable "tags" {
  type        = map(string)
  description = "Tags applied to the managed identity."
  default     = {}
}
