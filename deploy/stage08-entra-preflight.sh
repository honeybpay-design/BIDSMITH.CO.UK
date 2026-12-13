#!/usr/bin/env bash
set -euo pipefail
SUB="73902854-4738-4fc7-9e64-cdd6f8cfb6e3"
RG="rg-bidsmith-uk-prod"
EXPECTED_TENANT="fa1b3148-0425-4050-9d91-089aa25522ac"
az account set --subscription "$SUB"
ACTUAL_TENANT="$(az account show --query tenantId -o tsv)"
printf 'ENTRA_TENANT=%s\n' "$ACTUAL_TENANT"
if [[ "$ACTUAL_TENANT" != "$EXPECTED_TENANT" ]]; then
  echo "STOP: signed-in tenant differs from the verified BidSmith directory."
  exit 2
fi
echo "=== Matching app registrations (identifiers and redirect URIs only) ==="
az ad app list --filter "displayName eq 'BidSmith'" --query "[].{displayName:displayName,appId:appId,objectId:id,signInAudience:signInAudience,redirectUris:web.redirectUris}" -o json
echo "=== Container Apps (no secret values) ==="
az containerapp list -g "$RG" --query "[].{name:name,fqdn:properties.configuration.ingress.fqdn,mode:properties.template.containers[0].env[?name=='BIDSMITH_MODE'].value|[0],tenantConfigured:contains(to_string(properties.template.containers[0].env[].name),'ENTRA_TENANT_ID'),oidcClientConfigured:contains(to_string(properties.template.containers[0].env[].name),'OIDC_CLIENT_ID')}" -o json
echo "=== Key Vault names (no secret values) ==="
az keyvault list -g "$RG" --query "[].{name:name,location:location}" -o table
echo "PREFLIGHT_READ_ONLY_PASS"
