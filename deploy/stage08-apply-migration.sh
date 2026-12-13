#!/usr/bin/env bash
# Apply only Stage08 migration 004. This changes PostgreSQL schema, not Azure resources.
set -Eeuo pipefail
export AZURE_CORE_ONLY_SHOW_ERRORS=true
SUB="73902854-4738-4fc7-9e64-cdd6f8cfb6e3"
RESOURCE_TENANT="fa1b3148-0425-4050-9d91-089aa25522ac"
RG="rg-bidsmith-uk-prod"
PG="bidsmith-pg-93e18288"

az account set --subscription "$SUB"
ACTUAL_TENANT="$(az account show --subscription "$SUB" --query tenantId -o tsv)"
[[ "$ACTUAL_TENANT" == "$RESOURCE_TENANT" ]] || {
  echo "STOP: wrong Azure resource tenant. No database change made."
  exit 2
}
PGHOST="$(az postgres flexible-server show -g "$RG" -n "$PG" --query fullyQualifiedDomainName -o tsv)"
PGADMIN="$(az ad signed-in-user show --query userPrincipalName -o tsv)"
PGADMIN_TOKEN="$(az account get-access-token --resource-type oss-rdbms --query accessToken -o tsv)"
[[ -n "$PGHOST" && -n "$PGADMIN" && -n "$PGADMIN_TOKEN" ]]
export PGHOST PGADMIN PGADMIN_TOKEN
trap 'unset PGADMIN_TOKEN' EXIT

python3 -c 'import psycopg' || {
  echo "STOP: psycopg is not installed in this Cloud Shell. No database change made."
  exit 3
}
python3 database/tools/stage08_apply.py
