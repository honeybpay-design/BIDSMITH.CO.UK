#!/usr/bin/env bash
# Stage 04 / part 02. Private PostgreSQL migration + bounded real-data ingestion.
set -Eeuo pipefail
umask 077
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
cd "$HOME/projects/bidsmith/bidsmith-foundation"
SUB=Bidsmith; RG=rg-bidsmith-uk-prod; PG=bidsmith-pg-93e18288; APP=bidsmith-foundation
SID=$(az account show --subscription "$SUB" --query id -o tsv)
[[ "$SID" == 73902854-4738-4fc7-9e64-cdd6f8cfb6e3 ]]
A=(--subscription "$SID" -g "$RG")
[[ $(az postgres flexible-server show "${A[@]}" -n "$PG" --query network.publicNetworkAccess -o tsv) == Disabled ]]
HOST=$(az postgres flexible-server show "${A[@]}" -n "$PG" --query fullyQualifiedDomainName -o tsv)
[[ "$HOST" == "$PG.postgres.database.azure.com" ]]
ENV_ID=$(az containerapp env show "${A[@]}" -n cae-bidsmith-prod --query id -o tsv)
IMAGE=$(az containerapp show "${A[@]}" -n "$APP" --query 'properties.template.containers[0].image' -o tsv)
REG=${IMAGE%%/*}; [[ "$REG" == acrbidsmith93e18288.azurecr.io ]]
API_ID=$(az identity show "${A[@]}" -n id-bidsmith-api --query id -o tsv)
WORK_ID=$(az identity show "${A[@]}" -n id-bidsmith-worker --query id -o tsv)
API_OID=$(az identity show "${A[@]}" -n id-bidsmith-api --query principalId -o tsv)
WORK_OID=$(az identity show "${A[@]}" -n id-bidsmith-worker --query principalId -o tsv)
API_CLIENT=$(az identity show "${A[@]}" -n id-bidsmith-api --query clientId -o tsv)
WORK_CLIENT=$(az identity show "${A[@]}" -n id-bidsmith-worker --query clientId -o tsv)
OID=$(az ad signed-in-user show --query id -o tsv)
UPN=$(az ad signed-in-user show --query userPrincipalName -o tsv)
[[ -n "$UPN" && -n "$OID" && -n "$API_CLIENT" && -n "$WORK_CLIENT" && -n "$API_OID" && -n "$WORK_OID" ]]
TMP=$(mktemp -d); JOB="bidsmith-cdm-$(date -u +%H%M%S)-$$"; CREATED=0
cleanup(){
  if [[ "$CREATED" == 1 ]]; then
    az containerapp job delete "${A[@]}" -n "$JOB" --yes -o none || echo "CLEANUP REQUIRED: delete temporary job $JOB in Azure Portal; contains expiring admin token." >&2
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT
az postgres flexible-server microsoft-entra-admin list "${A[@]}" --server-name "$PG" -o json > "$TMP/admins.json"
ADMIN=$(python3 - "$TMP/admins.json" "$OID" "$UPN" <<'PY'
import json,sys
rows=json.load(open(sys.argv[1])); oid=sys.argv[2].lower(); upn=sys.argv[3]
for row in rows:
    p=row.get('properties',row)
    if str(p.get('objectId',row.get('name',''))).lower()==oid:
        print(p.get('principalName') or upn);break
else: raise SystemExit('Current CLI user is not a directly registered PostgreSQL Entra administrator; stopped.')
PY
)
test -f database/migrations/001_cdm.sql; test -f pipelines/fts.py
mkdir -p database/tools
cat > "$TMP/cdm_apply.py" <<'PY'
"""Private-network migration; no customer data; public procurement bounded ingest."""
import os, hashlib, json, pathlib, re
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from azure.identity import ManagedIdentityCredential
from fts import fetch

def connect(user,token,db='bidsmith'):
    return psycopg.connect(host=os.environ['PGHOST'],dbname=db,user=user,password=token,sslmode='verify-full',sslrootcert='/etc/ssl/certs/ca-certificates.crt',connect_timeout=15)

def identity(role,client):
    token=ManagedIdentityCredential(client_id=client).get_token('https://ossrdbms-aad.database.windows.net/.default').token
    return connect(role,token)

def main():
    admin=os.environ['PGADMIN']; token=os.environ.pop('PGADMIN_TOKEN')
    roles=[('id-bidsmith-api',os.environ['API_OID']),('id-bidsmith-worker',os.environ['WORK_OID'])]
    with connect(admin,token,'postgres') as c:
        for name,oid in roles:
            if not c.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(name,)).fetchone():
                c.execute("SELECT * FROM pg_catalog.pgaadauth_create_principal_with_oid(%s,%s,'service',false,false)",(name,oid))
            if c.execute("SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR pg_has_role(rolname,'azure_pg_admin','MEMBER') FROM pg_roles WHERE rolname=%s",(name,)).fetchone() != (False,):
                raise RuntimeError('Unexpected elevated runtime role: '+name)
    migration=pathlib.Path('001_cdm.sql').read_bytes(); digest=hashlib.sha256(migration).hexdigest()
    body=migration.decode(); body=re.sub(r'(?m)^BEGIN;\s*','',body,count=1); body=re.sub(r'(?m)^COMMIT;\s*$','',body,count=1)
    with connect(admin,token) as c:
        c.execute("SELECT pg_advisory_xact_lock(72202704)")
        c.execute('CREATE SCHEMA IF NOT EXISTS bidsmith_meta')
        c.execute('CREATE TABLE IF NOT EXISTS bidsmith_meta.migrations (version text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())')
        row=c.execute("SELECT sha256 FROM bidsmith_meta.migrations WHERE version='001_cdm'").fetchone()
        if row is None:
            c.execute(body,prepare=False)
            c.execute("INSERT INTO bidsmith_meta.migrations(version,sha256) VALUES ('001_cdm',%s)",(digest,))
        elif row[0]!=digest: raise RuntimeError('Migration checksum mismatch; stopped')
        # Only the public procurement schema is exposed at this stage; tenant access remains closed.
        for name,_ in roles:
            ident=sql.Identifier(name)
            c.execute(sql.SQL('GRANT CONNECT ON DATABASE bidsmith TO {}').format(ident))
            c.execute(sql.SQL('GRANT USAGE ON SCHEMA procurement TO {}').format(ident))
            c.execute(sql.SQL('GRANT SELECT ON procurement.releases TO {}').format(ident))
        c.execute('GRANT INSERT ON procurement.releases TO "id-bidsmith-worker"')
        c.execute('GRANT SELECT,INSERT,UPDATE ON procurement.ingestion_runs TO "id-bidsmith-worker"')
        count=c.execute("SELECT count(*) FROM information_schema.schemata WHERE schema_name=ANY(%s)",(['identity','procurement','bidding','documents','evidence','compliance','intelligence','workflow','billing','audit'],)).fetchone()[0]
        assert count==10
        rls=c.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=ANY(%s) AND c.relrowsecurity AND c.relforcerowsecurity",(['identity','bidding','documents','evidence','intelligence','workflow','billing','audit'],)).fetchone()[0]
        assert rls==14,rls
    del token
    print('CDM_MIGRATION_PASS schemas=10 forced_rls_tables=14',flush=True)
    rows=fetch(10)
    if not rows: raise RuntimeError('Public feed returned no releases')
    with identity('id-bidsmith-worker',os.environ['WORK_CLIENT']) as c:
        run=c.execute("INSERT INTO procurement.ingestion_runs(source,status) VALUES ('find-a-tender','running') RETURNING id").fetchone()[0]
        inserted=0
        for row in rows:
            args=[row[k] for k in ('source','ocid','release_id','sha256','published_at','source_url')]+[Jsonb(row['raw'])]
            inserted+=c.execute('INSERT INTO procurement.releases(source,ocid,release_id,sha256,published_at,source_url,raw) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',args).rowcount
        c.execute("UPDATE procurement.ingestion_runs SET status='succeeded',completed_at=now(),row_count=%s,details=%s WHERE id=%s",(len(rows),Jsonb({'bounded_sample':True,'inserted':inserted}),run))
    with identity('id-bidsmith-api',os.environ['API_CLIENT']) as c:
        for row in rows:
            assert c.execute('SELECT 1 FROM procurement.releases WHERE source=%s AND ocid=%s AND release_id=%s AND sha256=%s',tuple(row[k] for k in ('source','ocid','release_id','sha256'))).fetchone()
        assert c.execute("SELECT has_table_privilege(current_user,'procurement.releases','INSERT')").fetchone()==(False,)
        bids_oid=c.execute("SELECT c.oid FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='bidding' AND c.relname='bids' AND c.relkind IN ('r','p')").fetchone()
        assert bids_oid is not None, 'bidding.bids table missing'
        assert c.execute("SELECT has_schema_privilege(current_user,'bidding','USAGE')").fetchone()==(False,)
        assert c.execute("SELECT has_table_privilege(current_user,%s::oid,'SELECT')",(bids_oid[0],)).fetchone()==(False,)
    print(f'FTS_POSTGRES_PASS fetched={len(rows)} inserted={inserted} api_readback=PASS api_insert_denied=PASS tenant_read_denied=PASS',flush=True)
    print('CDM_DATABASE_SMOKE_PASS (bounded dataset; not full production acceptance)',flush=True)
if __name__=='__main__': main()
PY
python3 -m py_compile "$TMP/cdm_apply.py"
if [[ -e database/tools/cdm_apply.py ]]; then
  grep -Fq "has_table_privilege(current_user,'bidding.bids','SELECT')" database/tools/cdm_apply.py || { echo 'Unexpected existing migration tool; stopped'; exit 1; }
fi
cp "$TMP/cdm_apply.py" database/tools/cdm_apply.py
printf 'Existing private DB only. Temporary manual Container Apps Job. Short-lived PostgreSQL administrator access token is passed as a job secret, readable by authorised job operators until cleanup. No token in Git or command output. Only public FTS data. Runtime identities remain non-admin. Small job costs apply.\n'
read -r -p 'Type APPLY-CDM to run: ' ACK
[[ "$ACK" == APPLY-CDM ]] || exit 0
az account get-access-token --subscription "$SID" --resource-type oss-rdbms --query accessToken -o tsv > "$TMP/token"
python3 - "$TMP" "$ENV_ID" "$IMAGE" "$REG" "$API_ID" "$WORK_ID" "$HOST" "$ADMIN" "$API_OID" "$WORK_OID" "$API_CLIENT" "$WORK_CLIENT" <<'PY'
import json,sys,pathlib,base64,time
p,env,image,reg,api,worker,host,admin,ao,wo,ac,wc=sys.argv[1:];p=pathlib.Path(p)
token=(p/'token').read_text().strip(); claims=json.loads(base64.urlsafe_b64decode(token.split('.')[1]+'==='));assert claims['exp']-time.time()>300,'Token expires too soon'
files={'cdm_apply.py':(p/'cdm_apply.py').read_text(),'001_cdm.sql':pathlib.Path('database/migrations/001_cdm.sql').read_text(),'fts.py':pathlib.Path('pipelines/fts.py').read_text()}
payload=base64.b64encode(json.dumps(files).encode()).decode()
runner='import os,pathlib,runpy,sys,tempfile,base64,json; d=tempfile.mkdtemp(); os.chdir(d); sys.path.insert(0,d); files=json.loads(base64.b64decode('+repr(payload)+')); [pathlib.Path(k).write_text(v) for k,v in files.items()]; runpy.run_path("cdm_apply.py",run_name="__main__")'
assert chr(36) not in runner
values={'PGHOST':host,'PGADMIN':admin,'API_OID':ao,'WORK_OID':wo,'API_CLIENT':ac,'WORK_CLIENT':wc}
body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'PrivateCDMMigration'},'identity':{'type':'UserAssigned','userAssignedIdentities':{api:{},worker:{}}},'properties':{'environmentId':env,'configuration':{'triggerType':'Manual','replicaTimeout':600,'replicaRetryLimit':0,'manualTriggerConfig':{'parallelism':1,'replicaCompletionCount':1},'registries':[{'server':reg,'identity':worker}],'secrets':[{'name':'pg-admin-token','value':token}]},'template':{'containers':[{'name':'cdm','image':image,'command':['python','-c',runner],'env':[{'name':k,'value':v} for k,v in values.items()]+[{'name':'PGADMIN_TOKEN','secretRef':'pg-admin-token'}],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
(p/'job.json').write_text(json.dumps(body));(p/'token').unlink()
PY
CREATED=1
az rest --method put --url "https://management.azure.com/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.App/jobs/$JOB?api-version=2025-07-01" --body @"$TMP/job.json" -o none
rm -f "$TMP/job.json"
for i in {1..36}; do
 S=$(az containerapp job show "${A[@]}" -n "$JOB" --query properties.provisioningState -o tsv); echo "Job provisioning: $S"
 case "$S" in Succeeded) break;; Failed|Canceled) exit 1;; esac; sleep 5
done
[[ "$S" == Succeeded ]]
EXEC=$(az containerapp job start "${A[@]}" -n "$JOB" --query name -o tsv); [[ -n "$EXEC" ]]; echo "Execution: $EXEC"
for i in {1..65}; do
 S=$(az containerapp job execution show "${A[@]}" -n "$JOB" --job-execution-name "$EXEC" --query properties.status -o tsv); echo "Execution: $S"
 case "$S" in Succeeded|Failed|Stopped|Degraded) break;; esac; sleep 10
done
az containerapp job logs show "${A[@]}" -n "$JOB" --execution "$EXEC" --container cdm --tail 50 || true
[[ "$S" == Succeeded ]]
echo 'Stage 04 database smoke succeeded. Preview unchanged. Full dataset ingestion and application integration are pending.'
