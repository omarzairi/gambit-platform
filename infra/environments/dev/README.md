# Environment — dev

A minimal, cost-conscious Azure footprint: a resource group + VNet/subnet/NSG
([`network`](../../modules/network)), a small AKS cluster ([`aks`](../../modules/aks)), and a
user-assigned managed identity ([`iam`](../../modules/iam)).

## Prerequisites

- Terraform ≥ 1.5, Azure CLI (`az`).
- Azure credentials exported as environment variables (the Infra MCP server injects these from
  `.env` automatically; for manual runs, `export` them or `source` your `.env`):
  `ARM_SUBSCRIPTION_ID`, `ARM_TENANT_ID`, `ARM_CLIENT_ID`, `ARM_CLIENT_SECRET`.
- Region via `TF_VAR_location` or `dev.tfvars` (defaults to `eastus`).

## Remote state (first time)

```bash
cp backend.tf.tmpl backend.tf     # then fill in your storage account details
terraform init
```

To validate without any cloud account or backend (what CI does):

```bash
terraform init -backend=false
terraform validate
```

## Plan / apply

```bash
cp dev.tfvars.example dev.tfvars   # optional; adjust knobs
terraform plan  -var-file=dev.tfvars
terraform apply -var-file=dev.tfvars

terraform output -raw get_credentials_command | bash   # fetch kubeconfig
kubectl get nodes
```

## Teardown / cost control (avoid surprise billing)

```bash
# Pause between demos (no node billing):
az aks stop  --resource-group $(terraform output -raw resource_group_name) --name $(terraform output -raw cluster_name)
az aks start --resource-group $(terraform output -raw resource_group_name) --name $(terraform output -raw cluster_name)

# Full teardown:
terraform destroy -var-file=dev.tfvars
```
