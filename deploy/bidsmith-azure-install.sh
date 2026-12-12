#!/usr/bin/env bash
# BidSmith 2027: UK South MVP infrastructure. Run in Azure Cloud Shell (Bash).
# No website, DNS, live payments, sample containers or customer data are deployed.
set -Eeuo pipefail
export AZURE_CORE_ONLY_SHOW_ERRORS=true
export AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
trap 'printf "\nFAILED at line %s. Existing resources are NOT deleted. Fix Azure error and rerun.\n" "$LINENO" >&2' ERR
az account show -o table
SUB="${BIDSMITH_SUBSCRIPTION:-bidsmith-prod}"
az account set --subscription "$SUB"
SID=$(az account show --query id -o tsv)
LOC=uksouth
RG=rg-bidsmith-uk-prod
SFX=$(printf '%s' "$SID:$RG" | sha256sum | cut -c1-8)
BASE="/subscriptions/$SID/resourceGroups/$RG"
VNET=vnet-bidsmith-prod
KV="kv-bidsmith-$SFX"; ACR="acrbidsmith$SFX"; ST="stbidsmith$SFX"
PG="bidsmith-pg-$SFX"; AI="ai-bidsmith-$SFX"; DI="di-bidsmith-$SFX"
SEARCH="search-bidsmith-$SFX"; SB="sb-bidsmith-$SFX"
LOG=log-bidsmith-prod; APP=appi-bidsmith-prod; ENV=cae-bidsmith-prod
PROJECT=bidsmith-intelligence
DNS="$PG.private.postgres.database.azure.com"
CLI=$(az version --query '"azure-cli"' -o tsv)
python3 - "$CLI" <<'PY'
import sys
if tuple(map(int,sys.argv[1].split('.')[:3])) < (2,80,0):
    sys.exit('Azure CLI 2.80.0 or later required for Foundry project creation.')
PY
[[ $(az account list-locations --query "[?name=='$LOC'].name | [0]" -o tsv) == "$LOC" ]]
ADMIN_ID=$(az ad signed-in-user show --query id -o tsv)
ADMIN_NAME=$(az ad signed-in-user show --query userPrincipalName -o tsv)
[[ -n "$ADMIN_ID" && -n "$ADMIN_NAME" ]]
printf '\nSubscription: %s (%s)\nRegion: %s\nResource group: %s\n' "$SUB" "$SID" "$LOC" "$RG"
printf 'Paid resources: PostgreSQL B2s, Search Basic, Service Bus Standard, ACR Basic, monitoring, AI usage, Defender and networking. No hard cost cap.\n'
read -r -p 'Type DEPLOY to create these resources in the selected subscription: ' OK
[[ "$OK" == DEPLOY ]] || { echo 'Cancelled; no resources created.'; exit 0; }
step(){ printf '\n>>> %s\n' "$*"; }
# Run only if a resource does not already exist. Existing settings are not silently reset.
ensure(){ local id="$1"; shift; if az resource show --ids "$id" -o none 2>/dev/null; then echo "Exists: $id"; else "$@" -o none; fi; }
role(){ local who="$1" scope="$2" name="$3"; if [[ $(az role assignment list --assignee "$who" --scope "$scope" --query "[?roleDefinitionName=='$name'] | length(@)" -o tsv) == 0 ]]; then az role assignment create --assignee-object-id "$who" --assignee-principal-type ServicePrincipal --role "$name" --scope "$scope" -o none; fi; }
step 'Register Azure resource providers'
for p in Microsoft.Network Microsoft.ManagedIdentity Microsoft.KeyVault Microsoft.ContainerRegistry Microsoft.App Microsoft.OperationalInsights Microsoft.Insights Microsoft.DBforPostgreSQL Microsoft.Storage Microsoft.CognitiveServices Microsoft.Search Microsoft.ServiceBus Microsoft.Security; do
  az provider register --namespace "$p" --wait -o none
done
az group create -n "$RG" -l "$LOC" --tags Project=BidSmith Environment=Production Owner=Honey-B2024-Ltd -o none
step 'Network and identities'
VNETID="$BASE/providers/Microsoft.Network/virtualNetworks/$VNET"
ensure "$VNETID" az network vnet create -g "$RG" -n "$VNET" -l "$LOC" --address-prefixes 10.42.0.0/16
ensure "$VNETID/subnets/snet-apps" az network vnet subnet create -g "$RG" --vnet-name "$VNET" -n snet-apps --address-prefixes 10.42.0.0/23 --delegations Microsoft.App/environments
ensure "$VNETID/subnets/snet-postgres" az network vnet subnet create -g "$RG" --vnet-name "$VNET" -n snet-postgres --address-prefixes 10.42.2.0/24 --delegations Microsoft.DBforPostgreSQL/flexibleServers
ensure "$VNETID/subnets/snet-private" az network vnet subnet create -g "$RG" --vnet-name "$VNET" -n snet-private --address-prefixes 10.42.3.0/24
for n in id-bidsmith-api id-bidsmith-worker; do ensure "$BASE/providers/Microsoft.ManagedIdentity/userAssignedIdentities/$n" az identity create -g "$RG" -n "$n" -l "$LOC"; done
API_PID=$(az identity show -g "$RG" -n id-bidsmith-api --query principalId -o tsv)
WORK_PID=$(az identity show -g "$RG" -n id-bidsmith-worker --query principalId -o tsv)
step 'Key Vault and container registry'
KVID="$BASE/providers/Microsoft.KeyVault/vaults/$KV"
ACRID="$BASE/providers/Microsoft.ContainerRegistry/registries/$ACR"
ensure "$KVID" az keyvault create -g "$RG" -n "$KV" -l "$LOC" --enable-rbac-authorization true --enable-purge-protection true --public-network-access Disabled
ensure "$ACRID" az acr create -g "$RG" -n "$ACR" -l "$LOC" --sku Basic --admin-enabled false
step 'Private evidence storage'
STID="$BASE/providers/Microsoft.Storage/storageAccounts/$ST"
ensure "$STID" az storage account create -g "$RG" -n "$ST" -l "$LOC" --kind StorageV2 --sku Standard_LRS --min-tls-version TLS1_2 --https-only true --allow-blob-public-access false --allow-shared-key-access false --public-network-access Disabled
for c in quarantine originals derived evidence exports audit; do
  ensure "$STID/blobServices/default/containers/$c" az storage container-rm create -g "$RG" --storage-account "$ST" --name "$c"
 done
az storage account blob-service-properties update -g "$RG" --account-name "$ST" --enable-versioning true --enable-delete-retention true --delete-retention-days 14 -o none
step 'Private PostgreSQL 16 (Entra authentication only)'
ZONEID="$BASE/providers/Microsoft.Network/privateDnsZones/$DNS"
ensure "$ZONEID" az network private-dns zone create --subscription "$SID" -g "$RG" -n "$DNS"
ensure "$ZONEID/virtualNetworkLinks/bidsmith-link" az network private-dns link vnet create --subscription "$SID" -g "$RG" -z "$DNS" -n bidsmith-link --virtual-network "$VNETID" --registration-enabled false
PGID="$BASE/providers/Microsoft.DBforPostgreSQL/flexibleServers/$PG"
ensure "$PGID" az postgres flexible-server create -g "$RG" -n "$PG" -l "$LOC" --tier Burstable --sku-name Standard_B2s --storage-size 32 --version 16 --backup-retention 14 --subnet "$VNETID/subnets/snet-postgres" --private-dns-zone "$ZONEID" --microsoft-entra-auth Enabled --password-auth Disabled --admin-object-id "$ADMIN_ID" --admin-display-name "$ADMIN_NAME" --admin-type User --yes
ensure "$PGID/databases/bidsmith" az postgres flexible-server db create -g "$RG" --server-name "$PG" --name bidsmith
step 'Monitoring and Container Apps environment'
LOGID="$BASE/providers/Microsoft.OperationalInsights/workspaces/$LOG"
ensure "$LOGID" az monitor log-analytics workspace create -g "$RG" -n "$LOG" -l "$LOC" --retention-time 30
ensure "$BASE/providers/Microsoft.Insights/components/$APP" az monitor app-insights component create -g "$RG" --app "$APP" -l "$LOC" --workspace "$LOGID" --application-type web
LOG_CUSTOMER=$(az monitor log-analytics workspace show -g "$RG" -n "$LOG" --query customerId -o tsv)
LOG_KEY=$(az monitor log-analytics workspace get-shared-keys -g "$RG" -n "$LOG" --query primarySharedKey -o tsv)
ensure "$BASE/providers/Microsoft.App/managedEnvironments/$ENV" az containerapp env create -g "$RG" -n "$ENV" -l "$LOC" --infrastructure-subnet-resource-id "$VNETID/subnets/snet-apps" --enable-workload-profiles true --logs-workspace-id "$LOG_CUSTOMER" --logs-workspace-key "$LOG_KEY"
unset LOG_KEY
step 'Microsoft Foundry and Document Intelligence'
AIID="$BASE/providers/Microsoft.CognitiveServices/accounts/$AI"
DIID="$BASE/providers/Microsoft.CognitiveServices/accounts/$DI"
ensure "$AIID" az cognitiveservices account create -g "$RG" -n "$AI" -l "$LOC" --kind AIServices --sku S0 --custom-domain "$AI" --assign-identity --allow-project-management true --yes
ensure "$AIID/projects/$PROJECT" az cognitiveservices account project create -g "$RG" -n "$AI" --project-name "$PROJECT" --location "$LOC"
ensure "$DIID" az cognitiveservices account create -g "$RG" -n "$DI" -l "$LOC" --kind FormRecognizer --sku S0 --custom-domain "$DI" --yes
step 'Search and job queues'
SEARCHID="$BASE/providers/Microsoft.Search/searchServices/$SEARCH"
SBID="$BASE/providers/Microsoft.ServiceBus/namespaces/$SB"
ensure "$SEARCHID" az search service create -g "$RG" -n "$SEARCH" -l "$LOC" --sku basic --partition-count 1 --replica-count 1 --disable-local-auth true
ensure "$SBID" az servicebus namespace create -g "$RG" -n "$SB" -l "$LOC" --sku Standard --disable-local-auth true
for q in extraction drafting verification export policy-watch; do
  ensure "$SBID/queues/$q" az servicebus queue create -g "$RG" --namespace-name "$SB" -n "$q" --max-delivery-count 5 --enable-dead-lettering-on-message-expiration true
 done
step 'Private endpoints and DNS (storage, vault, AI, search)'
private_endpoint(){
  local n="$1" target="$2" group="$3" zone="$4" zid peid
  zid="$BASE/providers/Microsoft.Network/privateDnsZones/$zone"
  peid="$BASE/providers/Microsoft.Network/privateEndpoints/$n"
  ensure "$zid" az network private-dns zone create --subscription "$SID" -g "$RG" -n "$zone"
  ensure "$zid/virtualNetworkLinks/bidsmith-link" az network private-dns link vnet create --subscription "$SID" -g "$RG" -z "$zone" -n bidsmith-link --virtual-network "$VNETID" --registration-enabled false
  ensure "$peid" az network private-endpoint create --subscription "$SID" -g "$RG" -n "$n" -l "$LOC" --subnet "$VNETID/subnets/snet-private" --private-connection-resource-id "$target" --group-id "$group" --connection-name "$n"
  if ! az network private-endpoint dns-zone-group show -g "$RG" --endpoint-name "$n" -n default -o none 2>/dev/null; then
    az network private-endpoint dns-zone-group create --subscription "$SID" -g "$RG" --endpoint-name "$n" -n default --private-dns-zone "$zid" --zone-name "$group" -o none
  fi
}
private_endpoint pe-bidsmith-blob "$STID" blob privatelink.blob.core.windows.net
private_endpoint pe-bidsmith-vault "$KVID" vault privatelink.vaultcore.azure.net
private_endpoint pe-bidsmith-di "$DIID" account privatelink.cognitiveservices.azure.com
private_endpoint pe-bidsmith-search "$SEARCHID" searchService privatelink.search.windows.net
# Foundry uses several DNS zones; configure from the endpoint's own returned DNS requirements before disabling public access.
# Foundry is not used for customer data until its private-network / deployment checks are complete.
az resource update --ids "$DIID" --set properties.publicNetworkAccess=Disabled properties.disableLocalAuth=true -o none
az search service update -g "$RG" -n "$SEARCH" --public-access disabled -o none
step 'Runtime RBAC (no admin credentials in application)'
for who in "$API_PID" "$WORK_PID"; do
  role "$who" "$ACRID" AcrPull
  role "$who" "$KVID" 'Key Vault Secrets User'
  role "$who" "$SBID" 'Azure Service Bus Data Sender'
  role "$who" "$SEARCHID" 'Search Index Data Reader'
done
role "$WORK_PID" "$SBID" 'Azure Service Bus Data Receiver'
role "$WORK_PID" "$SEARCHID" 'Search Index Data Contributor'
role "$WORK_PID" "$DIID" 'Cognitive Services User'
role "$WORK_PID" "$AIID" 'Cognitive Services OpenAI User'
role "$API_PID" "$STID/blobServices/default/containers/quarantine" 'Storage Blob Data Contributor'
for c in quarantine originals derived evidence exports; do
  role "$WORK_PID" "$STID/blobServices/default/containers/$c" 'Storage Blob Data Contributor'
done
# Audit archival has no runtime writer yet; provision a separate append-only/immutable archival process before launch.
step 'Defender for this storage account only (paid, 10 GB/month scan cap)'
az rest --method put --url "https://management.azure.com${STID}/providers/Microsoft.Security/defenderForStorageSettings/current?api-version=2022-12-01-preview" --body '{"properties":{"isEnabled":true,"overrideSubscriptionLevelSettings":true,"malwareScanning":{"onUpload":{"isEnabled":true,"capGBPerMonth":10}},"sensitiveDataDiscovery":{"isEnabled":false}}}' -o none
step 'Read-back: deployed resources and PostgreSQL state'
az resource list -g "$RG" --query '[].{Name:name,Type:type,Region:location}' -o table
az postgres flexible-server show -g "$RG" -n "$PG" --query '{state:state,network:network,auth:authConfig}' -o json
az cognitiveservices account project show -g "$RG" -n "$AI" --project-name "$PROJECT" --query properties.provisioningState -o tsv
az resource list -g "$RG" -o json > "bidsmith-resource-inventory.json"
printf '\nINFRASTRUCTURE COMMANDS COMPLETED; not production acceptance.\n'
printf 'Pending: Foundry private networking and model quota/deployment; Entra External ID; PostgreSQL runtime roles/migrations; actual API/worker images; search indexes; CDR; immutable audit; monitoring alerts/budget; Stripe; staging and end-to-end validation.\n'
printf 'No DNS or website changes. No customer data until security tests pass.\n'
