"""Deploy a single short-lived Stage07 synthetic test job; no production writes except audit."""
import base64,json,os,pathlib,re,subprocess,tempfile,time,uuid,zlib
SID='73902854-4738-4fc7-9e64-cdd6f8cfb6e3';RG='rg-bidsmith-uk-prod';BASE=f'/subscriptions/{SID}/resourceGroups/{RG}'
IMAGE=os.environ['STAGE07_IMAGE']
need_image=re.fullmatch(r'acrbidsmith93e18288\.azurecr\.io/bidsmith-foundation@sha256:[a-f0-9]{64}',IMAGE)
if not need_image:raise RuntimeError('Invalid Stage07 image')
ROOT=pathlib.Path(__file__).resolve().parents[1]
FILES=['backend/document_workflow.py','backend/ai_orchestration.py','backend/workspace_review.py','database/migrations/003_workspace_review.sql','deploy/stage06/smoke.py','deploy/stage07/smoke.py']

def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def az(*args,output='json'):
    p=subprocess.run(['az',*args,*([] if args[:2]==('ad','signed-in-user') else ['--subscription',SID]),'--only-show-errors','-o',output],text=True,capture_output=True)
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
    api=rg('identity','show','-n','id-bidsmith-api');need(same(api['id'],BASE+'/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-bidsmith-api'),'Wrong API identity')
    signed=az('ad','signed-in-user','show');oid=signed['id']
    admins=rg('postgres','flexible-server','microsoft-entra-admin','list','--server-name','bidsmith-pg-93e18288');admin=None
    for a in admins:
        p=a.get('properties',a)
        if same(p.get('objectId',a.get('name')),oid):admin=p.get('principalName') or signed['userPrincipalName'];break
    need(admin,'Current CLI user not directly registered as PostgreSQL Entra administrator')
    commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip();need(re.fullmatch('[a-f0-9]{40}',commit),'Missing commit')
    for p in FILES:
        need(subprocess.check_output(['git','-C',str(ROOT),'show','HEAD:'+p])==(ROOT/p).read_bytes(),'Uncommitted source '+p)
    files={p:(ROOT/p).read_text() for p in FILES if not p.startswith('backend/')};files['backend/__init__.py']='__path__.append("/app/backend")\n';files['deploy/__init__.py']='';files['deploy/stage06/__init__.py']=''
    payload=base64.b64encode(zlib.compress(json.dumps(files).encode(),9)).decode()
    runner='import base64,zlib,json,sys,tempfile,pathlib,os,runpy; d=tempfile.mkdtemp(); os.chdir(d); sys.path.insert(0,d); files=json.loads(zlib.decompress(base64.b64decode('+repr(payload)+'))); [(pathlib.Path(k).parent.mkdir(parents=True,exist_ok=True),pathlib.Path(k).write_text(v)) for k,v in files.items()]; runpy.run_path("deploy/stage07/smoke.py",run_name="__main__")'
    need(len(runner)<30000 and chr(36) not in runner,'Unexpected command payload')
    rid=uuid.uuid4().hex[:12];job='bidsmith-stage07-'+rid;url='https://management.azure.com'+BASE+'/providers/Microsoft.App/jobs/'+job+'?api-version=2025-07-01'
    vals={'PGHOST':pg['fullyQualifiedDomainName'],'WORK_CLIENT':worker['clientId'],'BIDSMITH_STAGE07_SYNTHETIC':'YES','API_CLIENT':api['clientId'],'PGADMIN':admin,'STAGE06_RUN':'3ebeef0d-530b-4799-ac7d-87dd0e58b60c','STAGE06_MANIFEST_SHA':'dbff2a76f6e8c00624f9838984e6be2dccd35343b7997d6eb35aff87030c3f69','BIDSMITH_MODE':'closed','SOURCE_COMMIT':commit,'PYTHONUNBUFFERED':'1'}
    token=az('account','get-access-token','--resource-type','oss-rdbms')['accessToken'];claims=json.loads(base64.urlsafe_b64decode(token.split('.')[1]+'==='));need(claims['exp']-time.time()>300,'Admin token expires too soon')
    body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'SyntheticWorkspaceReview'},'identity':{'type':'UserAssigned','userAssignedIdentities':{worker['id']:{},api['id']:{}}},'properties':{'environmentId':env['id'],'configuration':{'triggerType':'Manual','replicaTimeout':900,'replicaRetryLimit':0,'manualTriggerConfig':{'parallelism':1,'replicaCompletionCount':1},'registries':[{'server':IMAGE.split('/')[0],'identity':worker['id']}],'secrets':[{'name':'pgadmin-token','value':token}]},'template':{'containers':[{'name':'workspace','image':IMAGE,'command':['python','-c',runner],'env':[{'name':k,'value':str(v)} for k,v in vals.items()]+[{'name':'PGADMIN_TOKEN','secretRef':'pgadmin-token'}],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
    print('Private synthetic job with new closed image; migration and seed only, temporary admin token secret (job operators can access until deletion). No AI/OCR/FTS or DNS changes.',flush=True)
    created=False;can_delete=False
    try:
        created=True;rest('put',url,body);del token,body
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
            p=subprocess.run(['az','containerapp','job','logs','show','--subscription',SID,'-g',RG,'-n',job,'--execution',ex,'--container','workspace','--tail','100'],text=True,capture_output=True)
            raw=p.stdout+'\n'+p.stderr
            if 'STAGE07_SYNTHETIC_WORKSPACE_PASS' in raw or 'Traceback' in raw:break
            time.sleep(5)
        evidence=pathlib.Path.home()/('bidsmith-stage07-'+rid+'.log');evidence.write_text(raw);print(raw);print('Evidence:',evidence,flush=True)
        can_delete=state=='Succeeded' and 'STAGE07_SYNTHETIC_WORKSPACE_PASS' in raw
        need(can_delete,'Synthetic acceptance unconfirmed; no automatic retry; job removed to protect admin token')
        print('STAGE07_SYNTHETIC_ACCEPTED',flush=True)
    finally:
        if created:
            rg('containerapp','job','delete','-n',job,'--yes',output='none');print('STAGE07_TEMP_JOB_CLEANUP_PASS',flush=True)
if __name__=='__main__':
    try:run()
    except Exception as e:print('STAGE07_BLOCKED:',e,flush=True);raise SystemExit(1)
