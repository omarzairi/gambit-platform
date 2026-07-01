# Terraform Module — AKS

Provisions a small, cost-conscious AKS cluster with a system-assigned managed identity, joined to a
subnet from the [`network`](../network) module.

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `name_prefix` | string | — | Prefix for the cluster name / DNS prefix. |
| `location` | string | — | Azure region. |
| `resource_group_name` | string | — | Existing resource group. |
| `subnet_id` | string | — | Subnet the node pool joins (from the `network` module). |
| `node_count` | number | `1` | Node count (1–5). |
| `node_size` | string | `Standard_B2s` | Node VM size (small/low-cost). |
| `kubernetes_version` | string | `null` | Null → Azure default. |
| `tags` | map(string) | `{}` | Tags. |

## Outputs

| Name | Description |
|------|-------------|
| `cluster_name` | Cluster name. |
| `cluster_id` | Cluster resource ID. |
| `node_resource_group` | Auto-managed node resource group. |
| `host` | API server endpoint (**sensitive**). |
| `kube_config_raw` | Raw kubeconfig (**sensitive**). |
| `get_credentials_command` | `az aks get-credentials ...` convenience command. |

## Getting cluster credentials

```bash
az aks get-credentials --resource-group <rg> --name <name>
# or use the module output:
terraform output -raw get_credentials_command | bash
kubectl get nodes
```

## 💸 Cost runbook (avoid surprise billing)

This is a personal/portfolio project — **stop or destroy the cluster when you are not demoing.**
AKS has no native auto-shutdown, so use one of:

```bash
# Cheapest between demos: stop compute (control plane stays, no node billing on the free tier cluster).
az aks stop  --resource-group <rg> --name <name>
az aks start --resource-group <rg> --name <name>

# Full teardown (removes everything this environment created):
cd infra/environments/dev
terraform destroy
```

Keeping `node_count = 1` on `Standard_B2s` is the minimal viable footprint. Scale up only for a demo,
then scale back down or `az aks stop`.
