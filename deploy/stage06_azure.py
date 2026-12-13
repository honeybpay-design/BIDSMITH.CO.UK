"""Deploy a single short-lived Stage06 synthetic test job; no production writes except audit."""
import base64,json,os,pathlib,re,subprocess,tempfile,time,uuid,zlib
SID='73902854-4738-4fc7-9e64-cdd6f8cfb6e3';RG='rg-bidsmith-uk-prod';BASE=f'/subscriptions/{SID}/resourceGroups/{RG}'
IMAGE='acrbidsmith93e18288.azurecr.io/bidsmith-documents@sha256:4c8c6dd343e3c9fde2380e7f744dca0a3b029c49a717dfda15b1d6bd36a2ea0a'
ROOT=pathlib.Path(__file__).resolve().parents[1]
FILES=['backend/document_workflow.py','backend/ai_orchestration.py','deploy/stage06/smoke.py']

def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def az(*args,output='json'):
    p=subprocess.run(['az',*args,'--subscription',SID,'--only-show-errors','-o',output],text=True,capture_output=True)
    if p.returncode:raise RuntimeError('Azure '+' '.join(args[:3])+': '+p.stderr.strip()[:1500])
    return json.loads(p.stdout) if output=='json' and p.stdout.strip() else p.stdout.strip()
def rg(*args,**kw):return az(*args,'-g',RG,**kw)
def rest(method,url,body=None):
    args=['rest','--method',method,'--url',url]
    if body is None:return az(*args)
    with tempfile.NamedTemporaryFile(mode='w',suffix='.json') as f:
        json.dump(body,f);f.flush();return az(*args,'--body','@'+f.name,output='none')
def same(x,y):return isinstance(x,str) and x.casefold()==y.casefold()
def run():
    need(az('account','show')['state']=='Enabled','Subscription disabled')
    pg=rg('postgres','flexible-server','show','-n','bidsmith-pg-93e18288');need(pg['network']['publicNetworkAccess']=='Disabled' and pg['state']=='Ready' and pg['fullyQualifiedDomainName']=='bidsmith-pg-93e18288.postgres.database.azure.com','PostgreSQL guard failed')
    st=rg('storage','account','show','-n','stbidsmith93e18288');need(st['publicNetworkAccess']=='Disabled','Storage guard failed')
    env=rg('containerapp','env','show','-n','cae-bidsmith-prod');need(same(env['id'],BASE+'/providers/Microsoft.App/managedEnvironments/cae-bidsmith-prod'),'Wrong environment')
    worker=rg('identity','show','-n','id-bidsmith-worker');need(same(worker['id'],BASE+'/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-bidsmith-worker'),'Wrong identity')
    for name in ('bidsmith-master','bidsmith-worker'):
        d=rg('cognitiveservices','account','deployment','show','-n','ai-bidsmith-93e18288','--deployment-name',name)
        need(d['properties']['provisioningState']=='Succeeded','Model not ready '+name)
        print('Model',name,d['properties'].get('model',{}),flush=True)
    commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip();need(re.fullmatch('[a-f0-9]{40}',commit),'Missing commit')
    for p in FILES:
        need(subprocess.check_output(['git','-C',str(ROOT),'show','HEAD:'+p])==(ROOT/p).read_bytes(),'Uncommitted source '+p)
    files={p:(ROOT/p).read_text() for p in FILES};files['backend/__init__.py']=''
    payload=base64.b64encode(zlib.compress(json.dumps(files).encode(),9)).decode()
    runner='import base64,zlib,json,sys,tempfile,pathlib,os,runpy; d=tempfile.mkdtemp(); os.chdir(d); sys.path.insert(0,d); files=json.loads(zlib.decompress(base64.b64decode('+repr(payload)+'))); [(pathlib.Path(k).parent.mkdir(parents=True,exist_ok=True),pathlib.Path(k).write_text(v)) for k,v in files.items()]; runpy.run_path("deploy/stage06/smoke.py",run_name="__main__")'
    need(len(runner)<30000 and chr(36) not in runner,'Unexpected command payload')
    rid=uuid.uuid4().hex[:12];job='bidsmith-stage06-'+rid;url='https://management.azure.com'+BASE+'/providers/Microsoft.App/jobs/'+job+'?api-version=2025-07-01'
    vals={'PGHOST':pg['fullyQualifiedDomainName'],'WORK_CLIENT':worker['clientId'],'BIDSMITH_STAGE06_SYNTHETIC':'YES','SOURCE_COMMIT':commit,'PYTHONUNBUFFERED':'1'}
    body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'SyntheticAIOrchestration'},'identity':{'type':'UserAssigned','userAssignedIdentities':{worker['id']:{}}},'properties':{'environmentId':env['id'],'configuration':{'triggerType':'Manual','replicaTimeout':900,'replicaRetryLimit':0,'manualTriggerConfig':{'parallelism':1,'replicaCompletionCount':1},'registries':[{'server':IMAGE.split('/')[0],'identity':worker['id']}]},'template':{'containers':[{'name':'orchestration','image':IMAGE,'command':['python','-c',runner],'env':[{'name':k,'value':str(v)} for k,v in vals.items()],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
    print('Existing image and worker; two bounded model requests maximum, synthetic only. No admin token, OCR, embedding, FTS, DNS or web changes. Azure compute/model/log/storage charges apply.',flush=True)
    created=False;can_delete=False
    try:
        rest('put',url,body);created=True
        for _ in range(40):
            state=rest('get',url)['properties']['provisioningState'];print('Provisioning:',state,flush=True)
            if state=='Succeeded':break
            need(state not in ('Failed','Canceled'),'Provisioning failed');time.sleep(5)
        else:raise RuntimeError('Job provisioning unconfirmed')
        ex=rg('containerapp','job','start','-n',job)['name'];print('Execution:',ex,flush=True)
        for _ in range(95):
            state=rg('containerapp','job','execution','show','-n',job,'--job-execution-name',ex)['properties']['status']
            print('Execution status:',state,flush=True)
            if state in ('Succeeded','Failed','Stopped','Degraded','Canceled'):break
            time.sleep(10)
        else:raise RuntimeError('Execution status not terminal; preserve job')
        raw=''
        for _ in range(6):
            p=subprocess.run(['az','containerapp','job','logs','show','--subscription',SID,'-g',RG,'-n',job,'--execution',ex,'--container','orchestration','--tail','100'],text=True,capture_output=True)
            raw=p.stdout+'\n'+p.stderr
            if 'STAGE06_SYNTHETIC_ORCHESTRATION_PASS' in raw or 'Traceback' in raw:break
            time.sleep(5)
        evidence=pathlib.Path.home()/('bidsmith-stage06-'+rid+'.log');evidence.write_text(raw);print(raw);print('Evidence:',evidence,flush=True)
        can_delete=state=='Succeeded' and 'STAGE06_SYNTHETIC_ORCHESTRATION_PASS' in raw
        need(can_delete,'Synthetic acceptance unconfirmed; job retained for diagnosis, no automatic retry')
        print('STAGE06_SYNTHETIC_ACCEPTED',flush=True)
    finally:
        if created and can_delete:
            rg('containerapp','job','delete','-n',job,'--yes',output='none');print('STAGE06_TEMP_JOB_CLEANUP_PASS',flush=True)
        elif created:print('STAGE06_JOB_RETAINED',job,flush=True)
if __name__=='__main__':
    try:run()
    except Exception as e:print('STAGE06_BLOCKED:',e,flush=True);raise SystemExit(1)
