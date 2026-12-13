#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
python3 - <<'PY'
import datetime as dt, json, os, pathlib, re, subprocess, time
SID='73902854-4738-4fc7-9e64-cdd6f8cfb6e3'
RG='rg-bidsmith-uk-prod'; ST='stbidsmith93e18288'
JOB='bidsmith-scan-audit-5bb538a60910'; EX=JOB+'-enw6tlu'
ROOT='https://'+ST+'.blob.core.windows.net/quarantine/stage05/audit-'
MARK='SCAN_AUDIT_FIXTURE '
BASE=f'/subscriptions/{SID}/resourceGroups/{RG}'

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def az(*args):
    p=subprocess.run(['az',*args,'--subscription',SID,'--only-show-errors','-o','json'],capture_output=True,text=True)
    if p.returncode: raise RuntimeError(p.stderr.strip()[:1600])
    return json.loads(p.stdout)

def rows(x):
    if isinstance(x,list):
        need(all(isinstance(r,dict) for r in x),'Invalid query rows');return x
    if isinstance(x,dict) and isinstance(x.get('tables'),list):
        return [dict(zip([c['name'] for c in t['columns']],r)) for t in x['tables'] for r in t['rows']]
    raise RuntimeError('Unexpected Log Analytics response')

def etag(s):
    if not isinstance(s,str): return ''
    return s.strip('"') if re.fullmatch(r'"?0x[0-9a-fA-F]+"?',s) else ''

def parse(msg):
    if not isinstance(msg,str) or MARK not in msg:return None
    body=msg.split(MARK,1)[1].strip()
    try: x=json.loads(body)
    except json.JSONDecodeError:
        # Recover only a fully present object with a doubled or unescaped ETag quote.
        fixed,n=re.subn(r'("etag"\s*:\s*)"(?:\\?"){1}(0x[0-9a-fA-F]+)(?:\\?"){1}"(?=\s*,)',r'\1"\2"',body)
        if n!=1:return None
        try:x=json.loads(fixed)
        except json.JSONDecodeError:return None
    if not isinstance(x,dict) or set(x)!={'uri','etag','sha256','expected'}:return None
    u=x.get('uri');h=x.get('sha256'); e=etag(x.get('etag'))
    if not isinstance(u,str) or not re.fullmatch(re.escape(ROOT)+'5bb538a60910[0-9a-f]{20}/(?:clean\\.pdf|eicar\\.txt)',u):return None
    if not isinstance(h,str) or not re.fullmatch('[a-f0-9]{64}',h) or not e:return None
    expected='CLEAN' if u.endswith('/clean.pdf') else 'BLOCKED'
    if x['expected']!=expected:return None
    return dict(x,etag=e)

def fixture_set(logrows):
    found={}
    for r in logrows:
        x=parse(r.get('Message'))
        if x:
            if x['uri'] in found:need(x==found[x['uri']],'Conflicting original upload metadata')
            found[x['uri']]=x
    if len(found)!=2:return None
    f=sorted(found.values(),key=lambda x:x['uri'])
    need(f[0]['uri'].rsplit('/',1)[0]==f[1]['uri'].rsplit('/',1)[0] and [x['expected'] for x in f]==['CLEAN','BLOCKED'],'Wrong fixture pair')
    return f

def verdict(f,records):
    matching=[r for r in records if r.get('Uri')==f['uri'] and etag(r.get('Etag'))==f['etag']]
    if not matching:return 'PENDING'
    if any(not r.get('CorrelationId') or not r.get('Finished') for r in matching):return 'BLOCKED_UNATTESTED'
    values={r.get('Verdict') for r in matching}
    if values=={'Malicious'}:return 'BLOCKED_MALICIOUS'
    if values=={'No Threat Found'} or values=={'No threats found'}:return 'CLEAN'
    return 'BLOCKED_OTHER'

def tests():
    p=ROOT+'5bb538a60910'+'a'*20+'/'
    f={'uri':p+'clean.pdf','etag':'"0xABC123"','sha256':'a'*64,'expected':'CLEAN'}
    g=dict(f,uri=p+'eicar.txt',expected='BLOCKED')
    raw=json.dumps(f); normalized=dict(f,etag='0xABC123')
    assert parse('F '+MARK+raw)==normalized
    assert parse(MARK+raw.replace('\\"0xABC123\\"','"0xABC123"'))==normalized
    assert parse(MARK+raw[:-2]) is None
    assert parse(MARK+raw.replace('5bb538a60910','000000000000')) is None
    assert fixture_set([{'Message':MARK+raw},{'Message':MARK+json.dumps(g)}])==[normalized,dict(g,etag='0xABC123')]
    r={'Uri':f['uri'],'Etag':'"0xABC123"','Verdict':'No Threat Found','CorrelationId':'abc','Finished':'2026-12-13T02:00:00Z'}
    assert verdict(normalized,[r])=='CLEAN' and verdict(normalized,[])=='PENDING'
    assert verdict(normalized,[dict(r,Etag='0xFFF')])=='PENDING'
    assert verdict(normalized,[dict(r,CorrelationId='')])=='BLOCKED_UNATTESTED'
    assert verdict(normalized,[dict(r,Verdict='Malicious')])=='BLOCKED_MALICIOUS'
    assert verdict(normalized,[r,dict(r,Verdict='Malicious')])=='BLOCKED_OTHER'

def main():
    tests();print('AUDIT_RECOVERY_UNIT_PASS',flush=True)
    need(az('account','show')['id'].lower()==SID,'Wrong subscription')
    w=az('rest','--method','get','--url','https://management.azure.com'+BASE+'/providers/Microsoft.OperationalInsights/workspaces/log-bidsmith-prod?api-version=2022-10-01')
    need(w['id'].lower()==(BASE+'/providers/Microsoft.OperationalInsights/workspaces/log-bidsmith-prod').lower(),'Wrong workspace')
    wid=w['properties']['customerId'];need(re.fullmatch(r'[0-9a-fA-F-]{36}',wid),'Invalid workspace')
    def query(kql):return rows(az('monitor','log-analytics','query','--workspace',wid,'--analytics-query',kql,'--timespan','P2D'))
    # Query the original console record, not a reconstruction from scan results.
    legacy=f'''ContainerAppConsoleLogs_CL | where TimeGenerated > ago(2d) | where tostring(column_ifexists("ContainerJobName_s", "")) == "{JOB}" or tostring(column_ifexists("JobName_s", "")) == "{JOB}" or tostring(column_ifexists("ContainerGroupName_s", "")) startswith "{EX}-" | where Log_s contains "{MARK}" | project TimeGenerated, Message=Log_s'''
    modern=f'''ContainerAppConsoleLogs | where TimeGenerated > ago(2d) | where tostring(column_ifexists("JobName", "")) == "{JOB}" or tostring(column_ifexists("ContainerGroupName", "")) startswith "{EX}-" | where Log contains "{MARK}" | project TimeGenerated, Message=Log'''
    logrows=[];fixtures=None
    for i in range(6):
        logrows=[]
        for kql in (legacy,modern):
            try:logrows.extend(query(kql))
            except RuntimeError as e: print('Console table unavailable:',str(e)[:250],flush=True)
        fixtures=fixture_set(logrows)
        if fixtures:break
        print('Original fixture records found:',sum(parse(r.get('Message')) is not None for r in logrows),flush=True)
        if i<5:time.sleep(15)
    evidence=pathlib.Path.home()/('bidsmith-scan-audit-recovery-'+EX+'.json')
    def save(state,**kw):
        # Do not log any other application content; only the selected synthetic job.
        data=dict(execution=EX,workspace_id=w['id'],checked_at=dt.datetime.now(dt.timezone.utc).isoformat(),state=state,**kw)
        tmp=evidence.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2));os.replace(tmp,evidence)
    if not fixtures:
        save('ORIGINAL_METADATA_UNCONFIRMED',original_console_records=logrows)
        raise RuntimeError('Original URI/ETag pair unavailable; no new uploads and no acceptance. Evidence: '+str(evidence))
    print('ORIGINAL_UPLOAD_METADATA_RECOVERED count=2',flush=True)
    prefix=fixtures[0]['uri'].rsplit('/',1)[0]+'/'
    kql=f'''StorageMalwareScanningResults | where TimeGenerated > ago(2d) | where StorageAccountName == "{ST}" and _SubscriptionId =~ "{SID}" | where ScannedObjectUri startswith "{prefix}" | project Uri=ScannedObjectUri,Etag=ScannedObjectEtag,Verdict=ScanResultType,CorrelationId=tostring(CorrelationId),Finished=tostring(ScanFinishedTimeUtc),TimeGenerated'''
    save('PENDING',fixtures=fixtures,original_console_records=logrows)
    for i in range(12):
        try:
            scan=query(kql); states=[verdict(f,scan) for f in fixtures]
            accepted=states==['CLEAN','BLOCKED_MALICIOUS']
            save('VERIFIED' if accepted else 'PENDING',fixtures=fixtures,original_console_records=logrows,scan_records=scan,verdicts=states)
            print('Defender verdicts:',states,flush=True)
            if accepted:
                print('STAGE05_DEFENDER_AUDIT_PASS exact_URI_ETag; original clean and EICAR scans',flush=True)
                print('Evidence:',evidence,flush=True);return
        except RuntimeError as e:print('Scan query:',str(e)[:500],flush=True)
        if i<11:time.sleep(20)
    raise RuntimeError('Trusted scan results not confirmed; quarantine stays closed. Evidence: '+str(evidence))

if os.environ.get('BIDSMITH_SELFTEST')=='1':
    tests();print('AUDIT_RECOVERY_UNIT_PASS')
else:
    try:main()
    except Exception as e:
        print('STAGE05_BLOCKED:',e,flush=True);raise SystemExit(1)
PY
