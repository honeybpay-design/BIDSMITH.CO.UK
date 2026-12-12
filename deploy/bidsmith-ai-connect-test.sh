#!/usr/bin/env bash
# One-shot, synthetic integration test. Does not modify the existing web app.
set -Eeuo pipefail
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
SUB=Bidsmith; RG=rg-bidsmith-uk-prod; JOB=bidsmith-ai-smoke; APP=bidsmith-foundation; AI=ai-bidsmith-93e18288
SID=$(az account show --subscription "$SUB" --query id -o tsv)
[[ "$SID" == 73902854-4738-4fc7-9e64-cdd6f8cfb6e3 ]] || { echo 'Wrong subscription; stopped.'; exit 1; }
A=(--subscription "$SID" -g "$RG")
ENV_ID=$(az containerapp env show "${A[@]}" -n cae-bidsmith-prod --query id -o tsv)
MI_ID=$(az identity show "${A[@]}" -n id-bidsmith-worker --query id -o tsv)
MI_CLIENT=$(az identity show "${A[@]}" -n id-bidsmith-worker --query clientId -o tsv)
IMAGE=$(az containerapp show "${A[@]}" -n "$APP" --query 'properties.template.containers[0].image' -o tsv)
REG=${IMAGE%%/*}
[[ "$REG" == acrbidsmith93e18288.azurecr.io && -n "$ENV_ID" && -n "$MI_CLIENT" && -n "$MI_ID" ]]
for D in bidsmith-master bidsmith-worker bidsmith-embedding; do
  [[ $(az cognitiveservices account deployment show "${A[@]}" -n "$AI" --deployment-name "$D" --query properties.provisioningState -o tsv) == Succeeded ]]
done
if [[ $(az containerapp job list "${A[@]}" --query "[?name=='$JOB'] | length(@)" -o tsv) != 0 ]]; then
  echo 'Test job already exists. No duplicate execution started.'
  az containerapp job execution list "${A[@]}" -n "$JOB" -o table
  exit 0
fi
printf 'One manual job, 3 small model calls, no automatic retry. Synthetic text only. Global inference may run outside UK. Costs apply.\n'
read -r -p 'Type TEST-AI to create and run: ' ACK
[[ "$ACK" == TEST-AI ]] || exit 0
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/smoke.py" <<'PY'
import json, os, httpx
from azure.identity import ManagedIdentityCredential
cred = ManagedIdentityCredential(client_id=os.environ['AZURE_CLIENT_ID'])
base = 'https://ai-bidsmith-93e18288.openai.azure.com/openai/v1/'
source = 'Synthetic tender TEST-001: submission deadline 2030-01-15; required insurance GBP 5000000.'
def call(path, body, scope='https://ai.azure.com/.default'):
    token = cred.get_token(scope).token
    with httpx.Client(timeout=120, follow_redirects=False) as c:
        r = c.post(base + path, json=body, headers={'Authorization':'Bearer '+token})
    print(body['model'], 'HTTP', r.status_code, flush=True)
    if not r.is_success:
        try: print('ERROR', r.json().get('error', {}).get('code'), flush=True)
        except Exception: pass
        r.raise_for_status()
    return r.json()
def response(model, prompt):
    obj=call('responses',{'model':model,'input':prompt,'max_output_tokens':1000,'store':False})
    if obj.get('status') != 'completed': raise RuntimeError('Response not completed: '+str(obj.get('status')))
    txt=''.join(c['text'] for m in obj.get('output',[]) if m.get('type')=='message' for c in m.get('content',[]) if c.get('type')=='output_text')
    if not txt: raise RuntimeError('Empty model answer')
    print(model, 'usage', json.dumps(obj.get('usage',{})), flush=True)
    return txt.strip()
worker=response('bidsmith-worker','Extract the deadline and insurance amount from this synthetic text. Return only JSON with keys deadline (ISO date string) and insurance_gbp (integer). '+source)
print('TERRA_RESULT',worker,flush=True)
master=response('bidsmith-master','Independently compare this worker JSON with the synthetic source. Return only PASS if both fields are exactly correct, otherwise FAIL. Source: '+source+'\nWorker JSON: '+worker)
print('ASTRA_REVIEW',master,flush=True)
# Independent deterministic assertion; an AI approval alone is not enough.
assert json.loads(worker)=={'deadline':'2030-01-15','insurance_gbp':5000000}, 'Worker facts mismatch'
assert master=='PASS', 'Master did not approve correct extraction'
e=call('embeddings',{'model':'bidsmith-embedding','input':source},scope='https://cognitiveservices.azure.com/.default')
v=e['data'][0]['embedding']; assert len(v)==3072 and all(isinstance(x,(float,int)) for x in v)
print('EMBEDDING_DIMENSIONS',len(v),flush=True)
print('AI_SMOKE_PASS',flush=True)
PY
python3 -m py_compile "$TMP/smoke.py"
python3 - "$TMP" "$ENV_ID" "$MI_ID" "$MI_CLIENT" "$IMAGE" "$REG" <<'PY'
import json,sys,pathlib
p,env,mi,client,image,reg=sys.argv[1:]; p=pathlib.Path(p)
body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'SyntheticAITest'},'identity':{'type':'UserAssigned','userAssignedIdentities':{mi:{}}},'properties':{'environmentId':env,'configuration':{'triggerType':'Manual','replicaTimeout':600,'replicaRetryLimit':0,'manualTriggerConfig':{'parallelism':1,'replicaCompletionCount':1},'registries':[{'server':reg,'identity':mi}]},'template':{'containers':[{'name':'ai-smoke','image':image,'command':['python','-c',(p/'smoke.py').read_text()],'env':[{'name':'AZURE_CLIENT_ID','value':client}],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
(p/'job.json').write_text(json.dumps(body))
PY
az rest --method put --url "https://management.azure.com/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.App/jobs/$JOB?api-version=2025-07-01" --body @"$TMP/job.json" -o none
for i in {1..36}; do
  S=$(az containerapp job show "${A[@]}" -n "$JOB" --query properties.provisioningState -o tsv)
  echo "Job provisioning: $S"
  [[ "$S" != Failed && "$S" != Canceled ]] || exit 1
  [[ "$S" == Succeeded ]] && break
  sleep 5
done
[[ "$S" == Succeeded ]] || { echo 'Job not ready; no execution started.'; exit 1; }
EXEC=$(az containerapp job start "${A[@]}" -n "$JOB" --query name -o tsv)
[[ -n "$EXEC" ]]
echo "Execution: $EXEC"
for i in {1..40}; do
  S=$(az containerapp job execution show "${A[@]}" -n "$JOB" --job-execution-name "$EXEC" --query properties.status -o tsv)
  echo "Execution status: $S"
  case "$S" in Succeeded|Failed|Stopped|Degraded) break;; esac
  sleep 10
done
az containerapp job logs show "${A[@]}" -n "$JOB" --execution "$EXEC" --container ai-smoke --tail 50 || echo 'Logs not available yet. See job execution in Azure Portal.'
echo "Final execution status: $S (success means the synthetic smoke assertions passed, not production acceptance)."
[[ "$S" == Succeeded ]]
