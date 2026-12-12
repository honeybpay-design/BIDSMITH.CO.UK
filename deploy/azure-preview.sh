#!/usr/bin/env bash
# Deploy a CLOSED preview only. No DNS, customer data, AI calls, billing or unrelated RG modifications.
set -Eeuo pipefail
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
trap 'echo "FAILED at line $LINENO. No automatic deletion. Review Azure error before retry." >&2' ERR
cd "$(dirname "${BASH_SOURCE[0]}")/.."
SUB='Bidsmith'; RG='rg-bidsmith-uk-prod'; LOC='uksouth'; ENV='cae-bidsmith-prod'; APP='bidsmith-foundation'
SID=$(az account show --subscription "$SUB" --query id -o tsv)
[[ -n "$SID" ]] && [[ $(az account show --subscription "$SID" --query state -o tsv) == Enabled ]]
az account set --subscription "$SID"
SFX=$(printf '%s' "$SID:$RG" | sha256sum | cut -c1-8)
ACR="acrbidsmith$SFX"
[[ $(az group show -n "$RG" --subscription "$SID" --query location -o tsv) == "$LOC" ]]
[[ $(az containerapp env show -g "$RG" -n "$ENV" --subscription "$SID" --query properties.provisioningState -o tsv) == Succeeded ]]
REG=$(az acr show -g "$RG" -n "$ACR" --subscription "$SID" --query loginServer -o tsv)
IDENTITY=$(az identity show -g "$RG" -n id-bidsmith-api --subscription "$SID" --query id -o tsv)
[[ -n "$REG" && -n "$IDENTITY" ]]
# Never update an existing application, even on retry; explicit review required.
if az containerapp show -g "$RG" -n "$APP" --subscription "$SID" -o none 2>/dev/null; then
  echo "Existing $APP found. No overwrite. Current URL:"; az containerapp show -g "$RG" -n "$APP" --subscription "$SID" --query properties.configuration.ingress.fqdn -o tsv; exit 0
fi
printf 'Subscription %s (%s)\nRG %s\nACR %s\nApplication %s\n' "$SUB" "$SID" "$RG" "$ACR" "$APP"
printf 'This builds an image and creates an externally reachable CLOSED preview. ACR build and runtime may incur cost. Sign-in and public forms disabled. No DNS change.\n'
read -r -p 'Type DEPLOY-PREVIEW to proceed: ' ACK
[[ "$ACK" == DEPLOY-PREVIEW ]] || exit 0
TAG="foundation-$(date -u +%Y%m%d%H%M%S)"
az acr build --subscription "$SID" -g "$RG" -r "$ACR" -t "bidsmith-foundation:$TAG" -f Dockerfile .
az containerapp create --subscription "$SID" -g "$RG" -n "$APP" --environment "$ENV" --image "$REG/bidsmith-foundation:$TAG" --user-assigned "$IDENTITY" --registry-server "$REG" --registry-identity "$IDENTITY" --ingress external --target-port 8000 --min-replicas 0 --max-replicas 1 --cpu 0.5 --memory 1Gi --env-vars BIDSMITH_MODE=closed -o none
FQDN=$(az containerapp show --subscription "$SID" -g "$RG" -n "$APP" --query properties.configuration.ingress.fqdn -o tsv)
printf '\nPreview URL: https://%s\nHealth: https://%s/health/live\nReadiness intentionally returns 503 while closed.\n' "$FQDN" "$FQDN"
az containerapp show --subscription "$SID" -g "$RG" -n "$APP" --query '{state:properties.provisioningState,revision:properties.latestRevisionName,readyRevision:properties.latestReadyRevisionName}' -o table
