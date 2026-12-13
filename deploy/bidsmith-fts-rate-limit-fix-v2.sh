#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
SID=73902854-4738-4fc7-9e64-cdd6f8cfb6e3
RG=rg-bidsmith-uk-prod
JOB=bidsmith-fts-ingestion
REPO="$HOME/projects/bidsmith/bidsmith-foundation"
IMAGE='acrbidsmith93e18288.azurecr.io/bidsmith-foundation@sha256:1c00089a9089f55a87e0fe1b45a7600b78d8ff1dce6630263344058624f4a289'
A=(--subscription "$SID" -g "$RG")
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
trap 'echo "FTS_RATE_PATCH_STOP line=$LINENO; no new job created" >&2' ERR
cd "$REPO"
[[ $(git branch --show-current) == main ]]
[[ $(az account show --subscription "$SID" --query state -o tsv) == Enabled ]]
URL="https://management.azure.com/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.App/jobs/$JOB?api-version=2025-07-01"
az rest --subscription "$SID" --method get --url "$URL" -o json > "$TMP/current.json"
ACTIVE=$(az containerapp job execution list "${A[@]}" -n "$JOB" --query "[?properties.status=='Running' || properties.status=='Processing' || properties.status=='Pending' || properties.status=='Unknown'].name" -o tsv)
[[ -z "$ACTIVE" ]] || { echo "Existing execution active; refusing to change running job: $ACTIVE"; exit 1; }
cat > "$TMP/azure_fts_schedule_v2.py" <<'PYWORKER'
"""Scheduled public FTS ingestion; imports sync from the already-tested image."""
from datetime import datetime, timedelta, timezone
import os, time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.request import Request, build_opener

MIN_INTERVAL = 15
MIN_COOLDOWN = 7200

class RateLimited(Exception):
    def __init__(self, until):
        self.until = until
        super().__init__('FTS HTTP 429; retry not before '+until.isoformat())

def retry_time(header, now):
    until = now + timedelta(seconds=MIN_COOLDOWN)
    if header:
        try:
            requested = now + timedelta(seconds=max(0, int(header)))
        except (ValueError, OverflowError):
            try:
                requested = parsedate_to_datetime(header)
                requested = (requested if requested.tzinfo else requested.replace(tzinfo=UTC)).astimezone(UTC)
            except (ValueError, TypeError, OverflowError):
                requested = until
        until = max(until, requested)
    return until

class PacedLoader:
    def __init__(self):
        self.last = None
    def __call__(self, url):
        import simplejson
        from pipelines.sync import validate_url, NoRedirect
        if self.last is not None:
            time.sleep(max(0, MIN_INTERVAL - (time.monotonic()-self.last)))
        self.last = time.monotonic()
        req = Request(validate_url(url), headers={'Accept':'application/json','User-Agent':'BidSmith-FTS/1.0'})
        try:
            with build_opener(NoRedirect).open(req, timeout=60) as response:
                data = response.read(32_000_001)
        except HTTPError as exc:
            if exc.code == 429:
                raise RateLimited(retry_time(exc.headers.get('Retry-After'),datetime.now(UTC))) from None
            raise
        if len(data)>32_000_000:
            raise ValueError('FTS page exceeds size limit')
        return simplejson.loads(data,use_decimal=True)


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
    from psycopg.types.json import Jsonb
    loader = PacedLoader()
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
            cooldown=conn.execute("""SELECT max((details->>'retry_not_before')::timestamptz)
                FROM procurement.ingestion_runs WHERE source='find-a-tender' AND status='partial'
                AND details->>'event'='rate_limit'""").fetchone()[0]
            initial=parse(os.environ['INITIAL_COOLDOWN'])
            cooldown=max(initial,cooldown) if cooldown else initial
            if cooldown > datetime.now(UTC):
                print(f'FTS_RATE_LIMIT_DEFERRED retry_not_before={stamp(cooldown)}; no requests sent',flush=True)
                return
            edges=completed_edges(conn)
            # Keep recent releases current before working on older material.
            recent=cursor(anchor,cutoff,edges)
            for _ in range(7):
                if recent >= cutoff or time.monotonic()-started>1200:
                    break
                end=min(cutoff,recent+timedelta(days=1))
                sync(conn,recent,end,size=100,load=loader)
                recent=cursor(anchor,cutoff,completed_edges(conn))
            if recent<cutoff:
                print(f'FTS_RECENT_CATCHUP_PENDING through={stamp(recent)} cutoff={stamp(cutoff)}',flush=True)
                return
            # Finish at most three historical days per execution; checkpoint each.
            for _ in range(3):
                if time.monotonic()-started>1200:
                    break
                historical=cursor(HISTORY_START,anchor,completed_edges(conn))
                if historical>=anchor:
                    break
                sync(conn,historical,min(anchor,historical+timedelta(days=1)),size=100,load=loader)
            edges=completed_edges(conn)
            history=cursor(HISTORY_START,anchor,edges)
            recent=cursor(anchor,cutoff,edges)
            total=conn.execute('SELECT count(*) FROM procurement.releases').fetchone()[0]
            print(f'FTS_INGESTION_PASS history_through={stamp(history)} recent_through={stamp(recent)} cutoff={stamp(cutoff)} stored_releases={total} backfill_complete={history==anchor} recent_complete={recent==cutoff}',flush=True)
        except RateLimited as exc:
            conn.execute("""INSERT INTO procurement.ingestion_runs(source,status,completed_at,row_count,details)
                VALUES ('find-a-tender','partial',now(),0,%s)""",(Jsonb({'event':'rate_limit','retry_not_before':stamp(exc.until)}),))
            print(f'FTS_RATE_LIMIT_DEFERRED retry_not_before={stamp(exc.until)}; incomplete window retained for replay',flush=True)
        finally:
            conn.execute('SELECT pg_advisory_unlock(%s)',(WRAPPER_LOCK,))

if __name__=='__main__':
    run()
PYWORKER
python3 - "$TMP" "$IMAGE" <<'PYPATCH'
import sys,json,pathlib,base64,runpy
from datetime import datetime,timedelta,timezone
p=pathlib.Path(sys.argv[1]); j=json.loads((p/'current.json').read_text()); props=j['properties']; c=props['configuration']; t=props['template']; container=t['containers'][0]
def require(condition, label, actual):
    if not condition:
        raise SystemExit(f'FTS_GUARD_STOP {label}: {actual!r}')
expected_id='/subscriptions/73902854-4738-4fc7-9e64-cdd6f8cfb6e3/resourceGroups/rg-bidsmith-uk-prod/providers/Microsoft.App/jobs/bidsmith-fts-ingestion'
require(j.get('id','').rstrip('/').casefold()==expected_id.casefold(),'resource ID',j.get('id'))
require(j.get('name','').casefold()=='bidsmith-fts-ingestion','job name',j.get('name'))
require(''.join(j.get('location','').split()).casefold()=='uksouth','region',j.get('location'))
require(props.get('provisioningState')=='Succeeded','provisioning state',props.get('provisioningState'))
require(c.get('triggerType')=='Schedule','trigger',c.get('triggerType'))
require(c['scheduleTriggerConfig']['cronExpression']=='15 */2 * * *','schedule',c['scheduleTriggerConfig']['cronExpression'])
require(len(t['containers'])==1 and container['name']=='ingest','container',container.get('name'))
require(container['image']==sys.argv[2],'image',container['image'])
require(j['identity']['type']=='UserAssigned','identity type',j['identity']['type'])
worker=list(j['identity']['userAssignedIdentities'])
require(len(worker)==1 and worker[0].lower().endswith('/resourcegroups/rg-bidsmith-uk-prod/providers/microsoft.managedidentity/userassignedidentities/id-bidsmith-worker'),'worker identity',worker)
require(c['registries'][0]['identity'].lower()==worker[0].lower(),'registry identity',c['registries'][0]['identity'])
values={x['name']:x['value'] for x in container['env']}
require(set(values) <= {'PGHOST','WORK_CLIENT','RECENT_ANCHOR','PYTHONUNBUFFERED','INITIAL_COOLDOWN'},'environment variable names',sorted(values))
require('RECENT_ANCHOR' in values and values.get('PGHOST')=='bidsmith-pg-93e18288.postgres.database.azure.com','database host or anchor',values.get('PGHOST'))
print('FTS_EXISTING_JOB_GUARD_PASS region='+j['location'])
# No live calls in this test.
m=runpy.run_path(str(p/'azure_fts_schedule_v2.py')); now=datetime.now(timezone.utc); r=m['retry_time']; assert r(None,now)==now+timedelta(hours=2); assert r('10',now)==now+timedelta(hours=2); assert r('14400',now)==now+timedelta(hours=4)
from email.utils import format_datetime
assert r(format_datetime(now.replace(microsecond=0)+timedelta(hours=5)),now)==now.replace(microsecond=0)+timedelta(hours=5)
assert r('bad',now)==now+timedelta(hours=2)
s=m['HISTORY_START']; d=timedelta(days=1); assert m['cursor'](s,s+3*d,{s:[s+d],s+d:[s+2*d]})==s+2*d
print('RATE_LIMIT_AND_CHECKPOINT_UNIT_PASS')
values['INITIAL_COOLDOWN']=(now+timedelta(hours=2)).isoformat()
code=base64.b64encode((p/'azure_fts_schedule_v2.py').read_bytes()).decode(); runner='import base64; exec(compile(base64.b64decode('+repr(code)+'),"azure_fts_schedule_v2.py","exec"),{"__name__":"__main__"})'
body={'location':'uksouth','tags':j.get('tags',{}),'identity':{'type':'UserAssigned','userAssignedIdentities':{worker[0]:{}}},'properties':{'environmentId':props['environmentId'],'configuration':{'triggerType':'Schedule','replicaTimeout':1800,'replicaRetryLimit':0,'scheduleTriggerConfig':{'cronExpression':'15 */2 * * *','parallelism':1,'replicaCompletionCount':1},'registries':[{'server':'acrbidsmith93e18288.azurecr.io','identity':worker[0]}]},'template':{'containers':[{'name':'ingest','image':sys.argv[2],'command':['python','-c',runner],'env':[{'name':k,'value':v} for k,v in values.items()],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
(p/'update.json').write_text(json.dumps(body)); print('Initial cooldown until:', values['INITIAL_COOLDOWN'])
PYPATCH
printf '%s\n' 'Update only the existing scheduled ingestion job; same image, identity, schedule and database. No immediate API request. Cooldown at least two hours; existing checkpoint data retained.'
read -r -p 'Type FIX-FTS to apply: ' ACK
[[ "$ACK" == FIX-FTS ]] || exit 0
# Preserve both deployment source versions and prevent clobbering user edits.
for pair in "$TMP/azure_fts_schedule_v2.py:pipelines/azure_fts_schedule_v2.py" "$(realpath "$0"):deploy/bidsmith-fts-rate-limit-fix-v2.sh"; do
 src=${pair%%:*}; dst=${pair#*:}; if [[ -e "$dst" ]]; then cmp -s "$src" "$dst" || { echo "Source differs: $dst"; exit 1; }; fi
done
az rest --subscription "$SID" --method put --url "$URL" --body @"$TMP/update.json" -o none
for i in {1..36}; do
 S=$(az containerapp job show "${A[@]}" -n "$JOB" --query properties.provisioningState -o tsv)
 echo "Provisioning: $S"
 case "$S" in Succeeded) break;; Failed|Canceled) exit 1;; esac
 sleep 5
done
[[ "$S" == Succeeded ]]
az rest --subscription "$SID" --method get --url "$URL" -o json > "$TMP/actual.json"
python3 - "$TMP" <<'PYVERIFY'
import json,sys,pathlib
p=pathlib.Path(sys.argv[1]); a=json.loads((p/'actual.json').read_text())['properties']; e=json.loads((p/'update.json').read_text())['properties']; ac=a['template']['containers'][0]; ec=e['template']['containers'][0]
assert ac['image']==ec['image'] and ac['command']==ec['command']; assert a['configuration']['scheduleTriggerConfig']['cronExpression']==e['configuration']['scheduleTriggerConfig']['cronExpression']; assert {x['name']:x['value'] for x in ac['env']}=={x['name']:x['value'] for x in ec['env']}
print('FTS_RATE_LIMIT_CONFIG_APPLIED (not ingestion acceptance)')
PYVERIFY
install -m 644 "$TMP/azure_fts_schedule_v2.py" pipelines/azure_fts_schedule_v2.py
if [[ $(realpath "$0") != "$REPO/deploy/bidsmith-fts-rate-limit-fix-v2.sh" ]]; then install -m 755 "$0" deploy/bidsmith-fts-rate-limit-fix-v2.sh; fi
git status --short
printf '%s\n' 'No manual start. Scheduled run will respect cooldown. No rebuild or migration.'
