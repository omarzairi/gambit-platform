# A user-assigned managed identity that workloads can attach to, plus one
# example least-privilege role assignment. Least-privilege by default: the
# example grants a read-only role, scoped narrowly (vision §9).
resource "azurerm_user_assigned_identity" "this" {
  name                = "${var.name_prefix}-identity"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_role_assignment" "example" {
  count                = var.create_role_assignment && var.role_assignment_scope != null ? 1 : 0
  scope                = var.role_assignment_scope
  role_definition_name = var.role_definition_name
  principal_id         = azurerm_user_assigned_identity.this.principal_id
}
