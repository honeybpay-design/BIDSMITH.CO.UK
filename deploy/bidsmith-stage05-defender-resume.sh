#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/stage05.py" <<'BIDSMITH_STAGE05_PY'
import traceback, base64, copy, datetime as dt, hashlib, json, os, pathlib, re, subprocess, sys, tempfile, time, uuid
SID='73902854-4738-4fc7-9e64-cdd6f8cfb6e3'; RG='rg-bidsmith-uk-prod'; BASE=f'/subscriptions/{SID}/resourceGroups/{RG}'
ARM='https://management.azure.com'; JOB='bidsmith-fts-ingestion'; ST='stbidsmith93e18288'; WORK='id-bidsmith-worker'
FTS_IMAGE='acrbidsmith93e18288.azurecr.io/bidsmith-foundation@sha256:1c00089a9089f55a87e0fe1b45a7600b78d8ff1dce6630263344058624f4a289'
DOC_IMAGE='acrbidsmith93e18288.azurecr.io/bidsmith-documents@sha256:4c8c6dd343e3c9fde2380e7f744dca0a3b029c49a717dfda15b1d6bd36a2ea0a'
JOBURL=f'{ARM}{BASE}/providers/Microsoft.App/jobs/{JOB}?api-version=2025-07-01'
STID=f'{BASE}/providers/Microsoft.Storage/storageAccounts/{ST}'; DEFID=STID+'/providers/Microsoft.Security/defenderForStorageSettings/current'
DEFURL=ARM+DEFID+'?api-version=2025-06-01'; DIAGURL=ARM+DEFID+'/providers/Microsoft.Insights/diagnosticSettings/service?api-version=2021-05-01-preview'
REPO=pathlib.Path.home()/'projects/bidsmith/bidsmith-foundation'; UTC=dt.timezone.utc

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def az(*args, jsonout=True, allow_fail=False):
    r=subprocess.run(['az',*args,'--subscription',SID,'--only-show-errors','-o','json' if jsonout else 'tsv'],capture_output=True,text=True)
    if r.returncode:
        if allow_fail: return None,r.stderr.strip()
        raise RuntimeError('Azure command failed: '+' '.join(args[:3])+'\n'+r.stderr.strip())
    return (json.loads(r.stdout) if r.stdout.strip() else {}) if jsonout else r.stdout.strip()
def rest(method,url,body=None,allow_fail=False):
    args=['rest','--method',method,'--url',url]
    if body is None:return az(*args,allow_fail=allow_fail)
    with tempfile.NamedTemporaryFile(mode='w',suffix='.json') as f:
        json.dump(body,f);f.flush();return az(*args,'--body','@'+f.name,allow_fail=allow_fail)
def safe_write(path,data):
    p=REPO/path; p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():need(p.read_bytes()==data,'Existing file differs: '+str(path));return
    p.write_bytes(data)
def wait_job(url):
    for _ in range(36):
        j=rest('get',url);state=j['properties']['provisioningState'];print('Provisioning:',state,flush=True)
        if state=='Succeeded':return j
        need(state not in ('Failed','Canceled'),'Job provisioning '+state);time.sleep(5)
    raise RuntimeError('Job provisioning not confirmed')
GATE=r"""# Trusted Defender scan-log gate. Caller must obtain records from authorised Azure Monitor; never from an upload payload.
from datetime import datetime

def verdict(expected, rows):
    # No record, mismatched ETag/URI, errors or conflicting results never release a file.
    def etag(x): return str(x or '').strip('"')
    if not expected.get('uri') or not etag(expected.get('etag')):return 'BLOCKED'
    matches=[r for r in rows if r.get('Uri')==expected['uri'] and etag(r.get('Etag'))==etag(expected['etag']) and r.get('CorrelationId') and r.get('Finished')]
    if not matches:return 'PENDING'
    values={r.get('Verdict') for r in matches}
    if 'Malicious' in values:return 'BLOCKED'
    if values=={'No Threat Found'} or values=={'No threats found'}:return 'CLEAN'
    return 'BLOCKED'
"""
def gate_test():
    ns={};exec(compile(GATE,'malware_gate.py','exec'),ns);v=ns['verdict']; expected={'uri':'https://example.invalid/x','etag':'"0x123"'}; r={'Uri':expected['uri'],'Etag':'0x123','Verdict':'No Threat Found','CorrelationId':'abc','Finished':'2026-12-13T00:00:00Z'}
    assert v(expected,[r])=='CLEAN';assert v(expected,[])=='PENDING';assert v(expected,[dict(r,Etag='other')])=='PENDING';assert v(expected,[dict(r,Uri='other')])=='PENDING'
    for bad in ['Malicious','Error','Not Scanned','unknown',None]:assert v(expected,[dict(r,Verdict=bad)])=='BLOCKED'
    assert v(expected,[r,dict(r,Verdict='Malicious')])=='BLOCKED';assert v(expected,[dict(r,CorrelationId='')])=='PENDING'
    return v

PROBE=r"""import os,sys,uuid,json,hashlib
from datetime import datetime,timezone
import httpx
from azure.identity import ManagedIdentityCredential
sys.path.insert(0,'/app/stage05')
from document_pipeline import fixture
c=ManagedIdentityCredential(client_id=os.environ['WORK_CLIENT']); h={'Authorization':'Bearer '+c.get_token('https://storage.azure.com/.default').token,'x-ms-version':'2023-11-03','x-ms-blob-type':'BlockBlob','If-None-Match':'*'}
base='https://stbidsmith93e18288.blob.core.windows.net/quarantine/stage05/audit-'+os.environ['AUDIT_ID']+'/'
# Standard harmless EICAR antivirus test marker, not actual malware. Never process it.
eicar=b'X5O!P%@AP[4'+bytes([92])+b'PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*'
for name,data,ct in [('clean.pdf',fixture(['Synthetic audit fixture only.']),'application/pdf'),('eicar.txt',eicar,'text/plain')]:
    r=httpx.put(base+name,headers={**h,'Content-Type':ct},content=data,timeout=60,follow_redirects=False);r.raise_for_status()
    print('SCAN_AUDIT_FIXTURE '+json.dumps({'uri':base+name,'etag':r.headers['etag'],'sha256':hashlib.sha256(data).hexdigest(),'expected':'CLEAN' if name=='clean.pdf' else 'BLOCKED'}),flush=True)
"""
def read_logs(raw):
    out=[]
    for line in raw.splitlines():
        try: s=json.loads(line).get('Log',line)
        except (ValueError,AttributeError):s=line
        if 'SCAN_AUDIT_FIXTURE ' in s:out.append(json.loads(s.split('SCAN_AUDIT_FIXTURE ',1)[1]))
    return out

def diagnostic_properties(result,wid):
    if isinstance(result,tuple):
        _,err=result
        need(any(x in err.casefold() for x in ('404','notfound','not found','does not exist')),'Diagnostic settings read failed: '+err)
        result={'properties':{}}
    need(isinstance(result,dict),'Unexpected diagnostic settings response')
    props=result.get('properties') or {}; need(isinstance(props,dict),'Invalid diagnostic properties')
    existing=props.get('workspaceId')
    need(existing is None or existing=='' or (isinstance(existing,str) and existing.casefold()==wid.casefold()),'Existing diagnostic workspace differs; no overwrite')
    logs=copy.deepcopy(props.get('logs') or []); need(isinstance(logs,list) and all(isinstance(x,dict) for x in logs),'Invalid diagnostic logs')
    matches=[x for x in logs if x.get('category')=='ScanResults']; need(len(matches)<=1,'Duplicate ScanResults category')
    ready=bool(existing and matches and matches[0].get('enabled') is True)
    if matches: matches[0]['enabled']=True
    else: logs.append({'category':'ScanResults','enabled':True})
    # Preserve other destinations, metrics and retention settings if present.
    body={k:copy.deepcopy(props[k]) for k in ('storageAccountId','eventHubAuthorizationRuleId','eventHubName','marketplacePartnerId','logAnalyticsDestinationType','metrics') if props.get(k) is not None}
    body.update(workspaceId=wid,logs=logs)
    return ready,{'properties':body}

def configure_scan_logs(wid):
    ready,body=diagnostic_properties(rest('get',DIAGURL,allow_fail=True),wid)
    if not ready:
        print('Configuring missing ScanResults workspace destination',flush=True)
        rest('put',DIAGURL,body)
    for i in range(12):
        ready,_=diagnostic_properties(rest('get',DIAGURL,allow_fail=True),wid)
        if ready:return
        if i<11:time.sleep(5)
    raise RuntimeError('ScanResults diagnostic configuration not confirmed; no fixtures uploaded')

def documents():
    print('>>> Stage 05 Defender evidence gate',flush=True); verdict=gate_test();print('MALWARE_GATE_UNIT_PASS',flush=True)
    safe_write('security/malware_gate.py',GATE.encode());safe_write('deploy/stage05/defender_audit_probe.py',PROBE.encode())
    d=rest('get',DEFURL)['properties'];need(d.get('isEnabled') is True and d.get('malwareScanning',{}).get('onUpload',{}).get('isEnabled') is True,'Defender on-upload scanning not enabled; do not bypass; review storage account settings')
    print('DEFENDER_ON_UPLOAD_ENABLED capGBPerMonth='+str(d['malwareScanning']['onUpload'].get('capGBPerMonth')),flush=True)
    st=az('storage','account','show','-g',RG,'-n',ST);need(st['publicNetworkAccess']=='Disabled','Storage not private')
    ws=rest('get',ARM+BASE+'/providers/Microsoft.OperationalInsights/workspaces/log-bidsmith-prod?api-version=2022-10-01')
    wid=ws.get('id'); need(isinstance(wid,str) and wid.casefold()==(BASE+'/providers/Microsoft.OperationalInsights/workspaces/log-bidsmith-prod').casefold(),'Workspace ID missing or wrong')
    wid_guid=ws.get('properties',{}).get('customerId'); need(isinstance(wid_guid,str) and bool(re.fullmatch(r'[0-9a-fA-F-]{36}',wid_guid)),'Workspace customerId missing')
    configure_scan_logs(wid)
    print('DEFENDER_AUDIT_LOG_CONFIGURED',flush=True)
    env=az('containerapp','env','show','-g',RG,'-n','cae-bidsmith-prod')['id']; worker=az('identity','show','-g',RG,'-n',WORK);runid=uuid.uuid4().hex; job='bidsmith-scan-audit-'+runid[:12]; url=f'{ARM}{BASE}/providers/Microsoft.App/jobs/{job}?api-version=2025-07-01'
    runner='import base64; exec(compile(base64.b64decode('+repr(base64.b64encode(PROBE.encode()).decode())+'),"defender_audit_probe.py","exec"))'
    body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'SyntheticDefenderAudit'},'identity':{'type':'UserAssigned','userAssignedIdentities':{worker['id']:{}}},'properties':{'environmentId':env,'configuration':{'triggerType':'Manual','replicaTimeout':300,'replicaRetryLimit':0,'manualTriggerConfig':{'parallelism':1,'replicaCompletionCount':1},'registries':[{'server':'acrbidsmith93e18288.azurecr.io','identity':worker['id']}]},'template':{'containers':[{'name':'audit','image':DOC_IMAGE,'command':['python','-c',runner],'env':[{'name':'WORK_CLIENT','value':worker['clientId']},{'name':'AUDIT_ID','value':runid},{'name':'PYTHONUNBUFFERED','value':'1'}],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
    fixtures=[]
    try:
        rest('put',url,body);wait_job(url); ex=az('containerapp','job','start','-g',RG,'-n',job)['name'];print('Scan audit execution:',ex,flush=True)
        for _ in range(45):
            state=az('containerapp','job','execution','show','-g',RG,'-n',job,'--job-execution-name',ex)['properties']['status']
            if state in ('Succeeded','Failed','Stopped','Degraded','Canceled'):break
            time.sleep(8)
        if state!='Succeeded':
            r=subprocess.run(['az','containerapp','job','logs','show','--subscription',SID,'-g',RG,'-n',job,'--execution',ex,'--container','audit','--tail','50'],capture_output=True,text=True)
            print(r.stdout,r.stderr,flush=True)
        need(state=='Succeeded','Fixture upload job '+state)
        for _ in range(4):
            r=subprocess.run(['az','containerapp','job','logs','show','--subscription',SID,'-g',RG,'-n',job,'--execution',ex,'--container','audit','--tail','50'],capture_output=True,text=True)
            fixtures=read_logs(r.stdout); 
            if len(fixtures)==2:break
            time.sleep(5)
        need(len(fixtures)==2,'No complete audit fixture metadata from job logs')
    finally:
        try:az('containerapp','job','delete','-g',RG,'-n',job,'--yes')
        except Exception as e:print('TEMP_JOB_CLEANUP_REQUIRED',job,str(e),flush=True)
    prefix='https://'+ST+'.blob.core.windows.net/quarantine/stage05/audit-'+runid+'/'
    need({x['uri'] for x in fixtures}=={prefix+'clean.pdf',prefix+'eicar.txt'},'Unexpected fixture URIs')
    evidence=pathlib.Path.home()/('bidsmith-scan-audit-'+runid+'.json')
    evidence.write_text(json.dumps({'fixtures':fixtures,'state':'PENDING'},indent=2));print('Audit evidence file:',evidence,flush=True)
    query=('StorageMalwareScanningResults | where TimeGenerated > ago(2h) | where StorageAccountName == "'+ST+'" | extend Uri=coalesce(tostring(column_ifexists("ScannedObjectUri","")),tostring(column_ifexists("BlobUri",""))), Etag=coalesce(tostring(column_ifexists("ScannedObjectEtag","")),tostring(column_ifexists("BlobEtag",""))) | where Uri startswith "'+prefix+'" | project Uri,Etag,Verdict=ScanResultType,CorrelationId=tostring(CorrelationId),Finished=tostring(ScanFinishedTimeUtc)')
    for i in range(16):
        try:
            rows=az('monitor','log-analytics','query','--workspace',wid_guid,'--analytics-query',query)
            if isinstance(rows,dict) and 'tables' in rows:
                rows=[dict(zip([c['name'] for c in t['columns']],r)) for t in rows['tables'] for r in t['rows']]
            need(isinstance(rows,list),'Unexpected Logs response shape')
            states=[verdict(x,rows) for x in fixtures];print('Defender verdicts:',states,flush=True)
            # Negative fixture must actually have malicious verdict, not just error.
            accepted=all(v==f['expected'] for v,f in zip(states,fixtures)) and any(r.get('Verdict')=='Malicious' and r.get('Uri')==prefix+'eicar.txt' and str(r.get('Etag','')).strip('"')==next(f['etag'] for f in fixtures if f['uri']==prefix+'eicar.txt').strip('"') for r in rows)
            evidence.write_text(json.dumps({'fixtures':fixtures,'scan_records':rows,'verdicts':states,'state':'VERIFIED' if accepted else 'PENDING'},indent=2))
            if accepted:
                print('STAGE05_DEFENDER_AUDIT_PASS exact_URI_ETag; clean and EICAR verdicts',flush=True);return
        except RuntimeError as e:print('Scan log query pending:',str(e)[:400],flush=True)
        if i<15:time.sleep(30)
    raise RuntimeError('Scan results not confirmed in bounded poll; keep quarantine closed; evidence '+str(evidence))

def main():
    gate_test();need(az('account','show')['state']=='Enabled','Subscription not Enabled');need(REPO.is_dir(),'Restore existing repository')
    remote=subprocess.check_output(['git','-C',str(REPO),'remote','get-url','origin'],text=True).strip().lower().rstrip('/')
    need(remote in ('https://github.com/honeybpay-design/bidsmith.co.uk.git','https://github.com/honeybpay-design/bidsmith.co.uk','git@github.com:honeybpay-design/bidsmith.co.uk.git'),'Wrong repo')
    print('Stage 05 only: configure missing scan-log destination, verify two synthetic quarantine fixtures with existing image; no FTS changes, OCR/AI, build, DNS or production upload. Azure job/log/scan charges may apply.',flush=True)
    if input('Type COMPLETE-45 to apply: ').strip()!='COMPLETE-45':return
    errors=[]
    for name,fn in [('05',documents)]:
        try:fn()
        except Exception as e:errors.append(name);traceback.print_exc();print('STAGE'+name+'_BLOCKED:',e,flush=True)
    print('Remaining production gates: actual FTS coverage; authenticated upload/CDM/outbox/queue, isolated validated CDR, real tenant isolation and AI data governance. No production acceptance claimed.',flush=True)
    if errors:sys.exit(1)

if __name__=='__main__':main()
BIDSMITH_STAGE05_PY
python3 "$TMP/stage05.py"
