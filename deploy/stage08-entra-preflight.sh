#!/usr/bin/env bash
# Read-only Stage08 preflight. Azure resources stay in the workforce tenant;
# customer sign-in is hosted by the separate Entra External ID tenant.
set -Eeuo pipefail
SUB="73902854-4738-4fc7-9e64-cdd6f8cfb6e3"
RG="rg-bidsmith-uk-prod"
RESOURCE_TENANT="fa1b3148-0425-4050-9d91-089aa25522ac"
CUSTOMER_TENANT="c1ff0d20-e48e-4ab1-8b80-40894d3d4be9"
CUSTOMER_DOMAIN="bidsmithcustomers.onmicrosoft.com"
APP="bidsmith-foundation"
KV="kv-bidsmith-93e18288"
MI="id-bidsmith-api"

az account set --subscription "$SUB"
ACTUAL_RESOURCE_TENANT="$(az account show --subscription "$SUB" --query tenantId -o tsv)"
printf 'AZURE_RESOURCE_TENANT=%s\n' "$ACTUAL_RESOURCE_TENANT"
[[ "$ACTUAL_RESOURCE_TENANT" == "$RESOURCE_TENANT" ]] || {
  echo "STOP: subscription tenant does not match the known Azure resource directory."
  exit 2
}

echo "=== CUSTOMER EXTERNAL TENANT ==="
printf 'Tenant ID: %s\nTenant domain: %s\n' "$CUSTOMER_TENANT" "$CUSTOMER_DOMAIN"
echo "=== Customer-tenant app registrations and user flows (read-only; no credentials) ==="
GRAPH_TOKEN=""
if GRAPH_TOKEN="$(az account get-access-token --tenant "$CUSTOMER_TENANT" --resource-type ms-graph --query accessToken -o tsv 2>/dev/null)" && [[ -n "$GRAPH_TOKEN" ]]; then
  curl -fsS -H "Authorization: Bearer $GRAPH_TOKEN" \
    "https://graph.microsoft.com/v1.0/applications?\$filter=startswith(displayName%2C%27BidSmith%27)&\$select=displayName%2CappId%2CsignInAudience%2Cweb" \
    | jq -c '.value[] | {displayName,appId,signInAudience,redirectUris:.web.redirectUris}' \
    || echo "App registration lookup unavailable; no changes made."
  curl -fsS -H "Authorization: Bearer $GRAPH_TOKEN" \
    "https://graph.microsoft.com/beta/identity/b2cUserFlows?\$select=id,userFlowType,displayName" \
    | jq -c '.value[] | {id,userFlowType,displayName}' \
    || echo "User-flow lookup unavailable; use the Entra portal to verify the existing flow."
else
  echo "Could not obtain a read-only Graph token for the customer tenant; no changes made."
fi
unset GRAPH_TOKEN

echo "=== Container App runtime configuration (no secret values) ==="
az containerapp show -g "$RG" -n "$APP" \
  --query "{fqdn:properties.configuration.ingress.fqdn,revision:properties.latestReadyRevisionName,mode:properties.template.containers[0].env[?name=='BIDSMITH_MODE'].value|[0],envNames:properties.template.containers[0].env[].name,secretNames:properties.configuration.secrets[].name}" -o json

echo "=== API managed identity Key Vault role assignments ==="
MI_PID="$(az identity show -g "$RG" -n "$MI" --query principalId -o tsv)"
KV_ID="$(az keyvault show -g "$RG" -n "$KV" --query id -o tsv)"
az role assignment list --assignee-object-id "$MI_PID" --scope "$KV_ID" \
  --query "[].{role:roleDefinitionName,scope:scope}" -o table

echo "STAGE08_READ_ONLY_PREFLIGHT_COMPLETE"
