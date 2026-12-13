#!/usr/bin/env bash
# Stage 04 continuation: reuse the accepted catalog image, no new ACR build.
set -Eeuo pipefail
umask 077
SID=73902854-4738-4fc7-9e64-cdd6f8cfb6e3
RG=rg-bidsmith-uk-prod
APP=bidsmith-foundation
PG=bidsmith-pg-93e18288
JOB=bidsmith-fts-ingestion
REG=acrbidsmith93e18288.azurecr.io
IMAGE="$REG/bidsmith-foundation@sha256:1c00089a9089f55a87e0fe1b45a7600b78d8ff1dce6630263344058624f4a289"
EXPECTED_TAG="$REG/bidsmith-foundation:catalog-467787f-20261213003354"
REPO="$HOME/projects/bidsmith/bidsmith-foundation"
SELF=$(realpath "$0")
LOG="$HOME/bidsmith-fts-ingestion-$(date -u +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1
PHASE=preflight
trap 'rc=$?; echo "FTS_INGESTION_STOP phase=$PHASE line=$LINENO exit=$rc log=$LOG" >&2; exit "$rc"' ERR
stop(){ echo "FTS_INGESTION_STOP phase=$PHASE: $*; log=$LOG" >&2; exit 1; }
step(){ PHASE="$1"; echo ">>> $PHASE"; }
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
A=(--subscription "$SID" -g "$RG")
[[ $(az account show --subscription "$SID" --query state -o tsv) == Enabled ]] || stop 'Subscription not enabled'
[[ -d "$REPO/.git" ]] || stop 'Existing repository missing; restore it from GitHub before saving deployment source.'
cd "$REPO"
case $(git remote get-url origin) in https://github.com/honeybpay-design/BIDSMITH.CO.UK.git|https://github.com/honeybpay-design/BIDSMITH.CO.UK|git@github.com:honeybpay-design/BIDSMITH.CO.UK.git) ;; *) stop 'Unexpected Git remote';; esac
[[ $(git branch --show-current) == main ]] || stop 'Expected main; no branch changed'
git merge-base --is-ancestor 467787f326f7b7ea1570ecd54986858f2ed344ed HEAD || stop 'Work baseline missing'
step accepted-image
CURRENT=$(az containerapp show "${A[@]}" -n "$APP" --query 'properties.template.containers[0].image' -o tsv)
MODE=$(az containerapp show "${A[@]}" -n "$APP" --query "properties.template.containers[0].env[?name=='BIDSMITH_MODE'].value | [0]" -o tsv)
[[ "$MODE" == catalog && ( "$CURRENT" == "$EXPECTED_TAG" || "$CURRENT" == "$IMAGE" ) ]] || stop "Expected accepted V3 catalog image and mode; found $CURRENT / $MODE. No changes made."
[[ $(az postgres flexible-server show "${A[@]}" -n "$PG" --query network.publicNetworkAccess -o tsv) == Disabled ]] || stop 'Database must remain private'
HOST=$(az postgres flexible-server show "${A[@]}" -n "$PG" --query fullyQualifiedDomainName -o tsv)
ENV_ID=$(az containerapp env show "${A[@]}" -n cae-bidsmith-prod --query id -o tsv)
WORK_ID=$(az identity show "${A[@]}" -n id-bidsmith-worker --query id -o tsv)
WORK_CLIENT=$(az identity show "${A[@]}" -n id-bidsmith-worker --query clientId -o tsv)
[[ -n "$HOST" && -n "$ENV_ID" && -n "$WORK_ID" && -n "$WORK_CLIENT" ]]
EXISTING=$(az resource list "${A[@]}" --resource-type Microsoft.App/jobs --query "[?name=='$JOB'].name | [0]" -o tsv)
if [[ "$EXISTING" == "$JOB" ]]; then
  az containerapp job show "${A[@]}" -n "$JOB" --query '{name:name,state:properties.provisioningState,schedule:properties.configuration.scheduleTriggerConfig.cronExpression,image:properties.template.containers[0].image}' -o json
  az containerapp job execution list "${A[@]}" -n "$JOB" --query '[].{name:name,status:properties.status,start:properties.startTime}' -o table
  echo 'Existing ingestion job preserved. No new job or run created.'; exit 0
fi
step approval
printf '%s\n' 'Reuse the verified image. Create ONE scheduled Container Apps Job in rg-bidsmith-uk-prod; no new database, no image build, no preview/DNS/auth changes.' 'Schedule every two hours UTC, 0.5 vCPU / 1 GiB, maximum 30 minutes per execution. Actual job, database, storage and log charges apply.' 'First ingest the latest seven days, then bounded historical batches from 2025-02-24. The job continues independently of Cloud Shell. No customer data or AI calls.'
read -r -p 'Type START-FTS to create the ingestion job: ' ACK
[[ "$ACK" == START-FTS ]] || exit 0
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
step prepare-worker
cat > "$TMP/azure_fts_schedule.py" <<'PY'
"""Scheduled public FTS ingestion; imports sync from the already-tested image."""
from datetime import datetime, timedelta, timezone
import os, time

UTC = timezone.utc
HISTORY_START = datetime(2025, 2, 24, tzinfo=UTC)
WRAPPER_LOCK = 72202706

def parse(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(UTC)

def cursor(start, limit, edges):
    """Follow only completed contiguous windows; overlapping samples cannot hide a gap."""
    while start < limit:
        candidates = [end for end in edges.get(start, ()) if start < end <= limit]
        if not candidates:
            break
        start = max(candidates)
    return start

def completed_edges(conn):
    edges = {}
    for a,b in conn.execute("""SELECT details->>'from', details->>'until'
        FROM procurement.ingestion_runs WHERE source='find-a-tender' AND status='succeeded'
        AND details ? 'from' AND details ? 'until'"""):
        start,end = parse(a),parse(b)
        if end > start:
            edges.setdefault(start, []).append(end)
    return edges

def run():
    import psycopg
    from azure.identity import ManagedIdentityCredential
    from pipelines.sync import sync, stamp
    anchor = parse(os.environ['RECENT_ANCHOR'])
    cutoff = datetime.now(UTC).replace(minute=0,second=0,microsecond=0) - timedelta(hours=1)
    if not HISTORY_START < anchor <= cutoff:
        raise ValueError('Invalid fixed recent-ingestion anchor')
    started=time.monotonic()
    credential=ManagedIdentityCredential(client_id=os.environ['WORK_CLIENT'])
    with psycopg.connect(host=os.environ['PGHOST'], dbname='bidsmith', user='id-bidsmith-worker',
        password=credential.get_token('https://ossrdbms-aad.database.windows.net/.default').token,
        sslmode='verify-full', sslrootcert='/etc/ssl/certs/ca-certificates.crt',
        connect_timeout=15, autocommit=True) as conn:
        if not conn.execute('SELECT pg_try_advisory_lock(%s)',(WRAPPER_LOCK,)).fetchone()[0]:
            print('FTS_ALREADY_RUNNING; no overlapping ingestion',flush=True);return
        try:
            edges=completed_edges(conn)
            # Keep recent releases current before working on older material.
            recent=cursor(anchor,cutoff,edges)
            if recent < cutoff:
                sync(conn,recent,min(cutoff,recent+timedelta(days=7)),size=50)
            # Finish at most four historical weeks per execution; commit/checkpoint after each.
            for _ in range(4):
                if time.monotonic()-started>1200:
                    break
                historical=cursor(HISTORY_START,anchor,completed_edges(conn))
                if historical>=anchor:
                    break
                sync(conn,historical,min(anchor,historical+timedelta(days=7)),size=50)
            edges=completed_edges(conn)
            history=cursor(HISTORY_START,anchor,edges)
            recent=cursor(anchor,cutoff,edges)
            total=conn.execute('SELECT count(*) FROM procurement.releases').fetchone()[0]
            print(f'FTS_INGESTION_PASS history_through={stamp(history)} recent_through={stamp(recent)} cutoff={stamp(cutoff)} stored_releases={total} backfill_complete={history==anchor} recent_complete={recent==cutoff}',flush=True)
        finally:
            conn.execute('SELECT pg_advisory_unlock(%s)',(WRAPPER_LOCK,))

if __name__=='__main__':
    run()
PY
python3 - "$TMP/azure_fts_schedule.py" <<'PY'
import runpy,sys
from datetime import timedelta
m=runpy.run_path(sys.argv[1]);s=m['HISTORY_START'];d=timedelta(days=1);c=m['cursor']
assert c(s,s+10*d,{s:[s+d],s+d:[s+3*d],s+4*d:[s+10*d]})==s+3*d
assert c(s,s+10*d,{s:[s+d,s+4*d],s+4*d:[s+10*d]})==s+10*d
assert c(s,s+10*d,{s:[s+11*d]})==s
print('CHECKPOINT_PLANNING_PASS')
PY
# Save reproducible source locally before provisioning, without replacing existing edits.
mkdir -p pipelines deploy
save_source(){
  local src="$1" dst="$2" mode="$3"
  if [[ -e "$dst" ]]; then
    cmp -s "$src" "$dst" || stop "Source file $dst differs; preserve existing edits."
  else
    install -m "$mode" "$src" "$dst"
  fi
}
save_source "$TMP/azure_fts_schedule.py" pipelines/azure_fts_schedule.py 644
save_source "$SELF" deploy/bidsmith-stage04-fts-ingestion.sh 755
step provision-ingestion
python3 - "$TMP" "$ENV_ID" "$IMAGE" "$REG" "$WORK_ID" "$HOST" "$WORK_CLIENT" <<'PY'
import json,sys,pathlib,base64
from datetime import datetime,timezone,timedelta
p,env,image,reg,worker,host,client=sys.argv[1:]; p=pathlib.Path(p)
anchor=(datetime.now(timezone.utc)-timedelta(days=7)).replace(hour=0,minute=0,second=0,microsecond=0).isoformat()
code=base64.b64encode((p/'azure_fts_schedule.py').read_bytes()).decode()
runner='import base64; exec(compile(base64.b64decode('+repr(code)+'),"azure_fts_schedule.py","exec"),{"__name__":"__main__"})'
values={'PGHOST':host,'WORK_CLIENT':client,'RECENT_ANCHOR':anchor,'PYTHONUNBUFFERED':'1'}
body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'PublicFTSIngestion'},'identity':{'type':'UserAssigned','userAssignedIdentities':{worker:{}}},'properties':{'environmentId':env,'configuration':{'triggerType':'Schedule','replicaTimeout':1800,'replicaRetryLimit':0,'scheduleTriggerConfig':{'cronExpression':'15 */2 * * *','parallelism':1,'replicaCompletionCount':1},'registries':[{'server':reg,'identity':worker}]},'template':{'containers':[{'name':'ingest','image':image,'command':['python','-c',runner],'env':[{'name':k,'value':v} for k,v in values.items()],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
(p/'job.json').write_text(json.dumps(body)); print('Fixed recent anchor:',anchor)
PY
az rest --subscription "$SID" --method put --url "https://management.azure.com/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.App/jobs/$JOB?api-version=2025-07-01" --body @"$TMP/job.json" -o none
for i in {1..36}; do
  S=$(az containerapp job show "${A[@]}" -n "$JOB" --query properties.provisioningState -o tsv)
  echo "Provisioning: $S"
  case "$S" in Succeeded) break;; Failed|Canceled) stop "Job provisioning $S; inspect the named job before retrying";; esac
  sleep 5
done
[[ "$S" == Succeeded ]] || stop 'Job provisioning not confirmed; inspect existing job before retrying'
step start-real-ingestion
EXEC=$(az containerapp job start "${A[@]}" -n "$JOB" --query name -o tsv)
[[ -n "$EXEC" ]]
echo "Execution: $EXEC"
# Do not wait for the full historical dataset. Check the first real execution only.
for i in {1..120}; do
  S=$(az containerapp job execution show "${A[@]}" -n "$JOB" --job-execution-name "$EXEC" --query properties.status -o tsv)
  echo "Execution: $S"
  case "$S" in Succeeded|Failed|Stopped|Degraded|Canceled) break;; esac
  sleep 10
done
az containerapp job logs show "${A[@]}" -n "$JOB" --execution "$EXEC" --container ingest --tail 50 || echo 'Execution log not available yet'
case "$S" in
 Succeeded) echo 'FTS_FIRST_EXECUTION_SUCCEEDED (see FTS_INGESTION_PASS for actual coverage; not a full-backfill claim)' ;;
 Failed|Stopped|Degraded|Canceled) stop "First execution $S. Scheduled job exists; inspect logs and delete this job if recurring ingestion should be stopped." ;;
 *) echo "FTS_EXECUTION_PENDING status=$S; job continues independently of this shell" ;;
esac
step saved-source
az containerapp job show "${A[@]}" -n "$JOB" --query '{name:name,state:properties.provisioningState,schedule:properties.configuration.scheduleTriggerConfig.cronExpression,image:properties.template.containers[0].image}' -o json
printf '%s\n' 'FTS_SCHEDULE_CREATED' 'No image rebuild, migration, preview deployment or DNS change.' 'Source saved in pipelines/azure_fts_schedule.py and deploy/bidsmith-stage04-fts-ingestion.sh.' "Log: $LOG"
git status --short
