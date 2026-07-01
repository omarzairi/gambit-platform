# Terraform Module — IAM

Creates a **user-assigned managed identity** plus one **example least-privilege role assignment**.
This is the seed of the per-module least-privilege identity story (vision §5.2 / §9): workloads attach
this identity instead of using standing credentials, and the example assignment shows the pattern
(read-only, narrowly scoped) to extend later (e.g. `AcrPull` scoped to a specific ACR).

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `name_prefix` | string | — | Prefix for the identity name. |
| `location` | string | — | Azure region. |
| `resource_group_name` | string | — | Existing resource group. |
| `create_role_assignment` | bool | `true` | Toggle the example assignment. |
| `role_assignment_scope` | string | `null` | Scope for the assignment (null skips it). |
| `role_definition_name` | string | `Reader` | Built-in role to assign. |
| `tags` | map(string) | `{}` | Tags. |

## Outputs

| Name | Description |
|------|-------------|
| `identity_id` | Managed identity resource ID. |
| `client_id` | Client ID (for workload federation). |
| `principal_id` | Principal/object ID. |

> **Note:** Creating role assignments requires your service principal to have `Microsoft.Authorization/roleAssignments/write`
> (e.g. Owner or User Access Administrator) on the target scope. If it doesn't, set
> `create_role_assignment = false`.
