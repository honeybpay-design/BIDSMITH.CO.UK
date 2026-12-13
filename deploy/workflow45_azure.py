"""One private synthetic integration job, reuses accepted image and existing resources."""
import base64, json, os, pathlib, re, subprocess, sys, tempfile, time, uuid, zlib
SID='73902854-4738-4fc7-9e64-cdd6f8cfb6e3';RG='rg-bidsmith-uk-prod';BASE=f'/subscriptions/{SID}/resourceGroups/{RG}'
ARM='https://management.azure.com'; PG='bidsmith-pg-93e18288'; ST='stbidsmith93e18288'; SB='sb-bidsmith-93e18288'
IMAGE='acrbidsmith93e18288.azurecr.io/bidsmith-documents@sha256:4c8c6dd343e3c9fde2380e7f744dca0a3b029c49a717dfda15b1d6bd36a2ea0a'
ROOT=pathlib.Path.home()/'projects/bidsmith/bidsmith-foundation'
FILES=['backend/document_workflow.py','database/migrations/002_document_workflow.sql','pipelines/fts_coverage.py','deploy/stage05/workflow_smoke.py']

def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def az(*args,output='json'):
    p=subprocess.run(['az',*args,*([] if args[:2]==('ad','signed-in-user') else ['--subscription',SID]),'--only-show-errors','-o',output],text=True,capture_output=True)
    if p.returncode:raise RuntimeError('Azure '+ ' '.join(args[:3])+': '+p.stderr.strip()[:2000])
    if output=='json':return json.loads(p.stdout) if p.stdout.strip() else None
    return p.stdout.strip()
def rg(*args,**kwargs):return az(*args,'-g',RG,**kwargs)
def rest(method,url,body=None):
    args=['rest','--method',method,'--url',url]
    if body is None:return az(*args)
    with tempfile.NamedTemporaryFile(mode='w',suffix='.json') as f:
        json.dump(body,f);f.flush();return az(*args,'--body','@'+f.name,output='none')
def same(x,y):return isinstance(x,str) and x.lower()==y.lower()
def guarded_identity(name):
    d=rg('identity','show','-n',name);need(same(d['id'],BASE+'/providers/Microsoft.ManagedIdentity/userAssignedIdentities/'+name),'Identity outside project');return d

def run():
    need(az('account','show')['state']=='Enabled','Wrong or disabled subscription')
    need(ROOT.is_dir(),'Existing Git checkout missing')
    remote=subprocess.check_output(['git','-C',str(ROOT),'remote','get-url','origin'],text=True).strip().lower().rstrip('/')
    need(remote in ('https://github.com/honeybpay-design/bidsmith.co.uk.git','https://github.com/honeybpay-design/bidsmith.co.uk','git@github.com:honeybpay-design/bidsmith.co.uk.git'),'Wrong repository')
    st=rg('storage','account','show','-n',ST);need(st['publicNetworkAccess']=='Disabled','Storage is not private')
    pg=rg('postgres','flexible-server','show','-n',PG);need(pg['network']['publicNetworkAccess']=='Disabled' and pg['state']=='Ready' and pg['fullyQualifiedDomainName']==PG+'.postgres.database.azure.com','Unexpected PostgreSQL configuration')
    env=rg('containerapp','env','show','-n','cae-bidsmith-prod');need(same(env['id'],BASE+'/providers/Microsoft.App/managedEnvironments/cae-bidsmith-prod'),'Wrong environment')
    ws=rg('monitor','log-analytics','workspace','show','-n','log-bidsmith-prod');need(same(ws['id'],BASE+'/providers/Microsoft.OperationalInsights/workspaces/log-bidsmith-prod'),'Wrong workspace')
    sb=rg('servicebus','namespace','show','-n',SB);need(same(sb['id'],BASE+'/providers/Microsoft.ServiceBus/namespaces/'+SB) and sb['disableLocalAuth'] is True,'Service Bus must use Entra only')
    defender=rest('get',ARM+st['id']+'/providers/Microsoft.Security/defenderForStorageSettings/current?api-version=2025-06-01')['properties']
    need(defender.get('isEnabled') is True and defender['malwareScanning']['onUpload']['isEnabled'] is True,'Defender not enabled')
    api=guarded_identity('id-bidsmith-api');worker=guarded_identity('id-bidsmith-worker')
    signed=az('ad','signed-in-user','show'); oid=signed['id']
    admins=rg('postgres','flexible-server','microsoft-entra-admin','list','--server-name',PG)
    admin=None
    for a in admins:
        p=a.get('properties',a)
        if same(p.get('objectId',a.get('name')),oid):admin=p.get('principalName') or signed['userPrincipalName'];break
    need(admin,'Current CLI user not directly registered as PostgreSQL Entra administrator')
    rid=uuid.uuid4().hex[:12]; job='bidsmith-workflow45-'+rid; queue='stage05-smoke-'+rid; identity='id-bs-scan-'+rid
    joburl=ARM+BASE+'/providers/Microsoft.App/jobs/'+job+'?api-version=2025-07-01'
    flags={'identity':False,'queue':False,'job':False};role=None;ex=None
    print('Guard checks passed. Existing image; no build, no website or FTS update.',flush=True)
    print('Stage 04 coverage will be read from PostgreSQL; Stage 05: additive migration, synthetic tenants, one private job/temporary queue and scan-log identity, one synthetic OCR request. No Astra/Terra, embedding, real uploads, or DNS. Synthetic audit rows and blobs retained. A short-lived admin token is a temporary job secret; authorized job operators could access it until job deletion. Azure job, storage, scan, log, OCR and messaging usage can incur charges.',flush=True)
    if input('Type APPLY-WORKFLOW45 to apply: ').strip()!='APPLY-WORKFLOW45':return
    try:
        flags['identity']=True
        scan=rg('identity','create','-n',identity,'-l','uksouth');need(same(scan['id'],BASE+'/providers/Microsoft.ManagedIdentity/userAssignedIdentities/'+identity),'Unexpected created identity')
        role=az('role','assignment','create','--assignee-object-id',scan['principalId'],'--assignee-principal-type','ServicePrincipal','--role','Log Analytics Reader','--scope',ws['id'])['id']
        flags['queue']=True
        q=rg('servicebus','queue','create','--namespace-name',SB,'-n',queue,'--lock-duration','PT5M','--enable-duplicate-detection','false','--max-delivery-count','5','--enable-dead-lettering-on-message-expiration','true','--default-message-time-to-live','P1D')
        need(q['name']==queue and q['requiresDuplicateDetection'] is False,'Unexpected smoke queue config')
        token=az('account','get-access-token','--resource-type','oss-rdbms')['accessToken'];claims=json.loads(base64.urlsafe_b64decode(token.split('.')[1]+'==='));need(claims['exp']-time.time()>300,'Admin token expires too soon')
        files={p:(ROOT/p).read_text() for p in FILES};files['backend/__init__.py']='';files['pipelines/__init__.py']=''
        payload=base64.b64encode(zlib.compress(json.dumps(files).encode(),9)).decode()
        runner='import base64,zlib,json,sys,tempfile,pathlib,os,runpy; d=tempfile.mkdtemp(); os.chdir(d); sys.path.insert(0,d); files=json.loads(zlib.decompress(base64.b64decode('+repr(payload)+'))); [(pathlib.Path(k).parent.mkdir(parents=True,exist_ok=True),pathlib.Path(k).write_text(v)) for k,v in files.items()]; runpy.run_path("deploy/stage05/workflow_smoke.py",run_name="__main__")'
        need(chr(36) not in runner and len(runner)<30000,'Unexpected command payload')
        values={'PGHOST':pg['fullyQualifiedDomainName'],'PGADMIN':admin,'API_CLIENT':api['clientId'],'WORK_CLIENT':worker['clientId'],'SCAN_CLIENT':scan['clientId'],'WORKSPACE_ID':ws['customerId'],'SMOKE_QUEUE':queue,'BIDSMITH_SYNTHETIC_INTEGRATION':'YES'}
        body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'SyntheticDocumentWorkflow'},'identity':{'type':'UserAssigned','userAssignedIdentities':{api['id']:{},worker['id']:{},scan['id']:{}}},'properties':{'environmentId':env['id'],'configuration':{'triggerType':'Manual','replicaTimeout':1500,'replicaRetryLimit':0,'manualTriggerConfig':{'parallelism':1,'replicaCompletionCount':1},'registries':[{'server':IMAGE.split('/')[0],'identity':worker['id']}],'secrets':[{'name':'pgadmin-token','value':token}]},'template':{'containers':[{'name':'workflow','image':IMAGE,'command':['python','-c',runner],'env':[{'name':k,'value':str(v)} for k,v in values.items()]+[{'name':'PGADMIN_TOKEN','secretRef':'pgadmin-token'}],'resources':{'cpu':1.0,'memory':'2Gi'}}]}}}
        flags['job']=True;rest('put',joburl,body);del token,body
        for i in range(50):
            state=rest('get',joburl)['properties']['provisioningState'];print('Provisioning:',state,flush=True)
            if state=='Succeeded':break
            need(state not in ('Failed','Canceled'),'Job provisioning failed');time.sleep(5)
        else:raise RuntimeError('Job provisioning not confirmed')
        ex=rg('containerapp','job','start','-n',job)['name'];print('Workflow execution:',ex,flush=True)
        for i in range(160):
            state=rg('containerapp','job','execution','show','-n',job,'--job-execution-name',ex)['properties']['status']
            if i%3==0 or state in ('Succeeded','Failed','Stopped','Degraded','Canceled'):print('Execution:',state,flush=True)
            if state in ('Succeeded','Failed','Stopped','Degraded','Canceled'):break
            time.sleep(10)
        # Save original CLI output, no fragile nested JSON re-parsing needed.
        evidence=pathlib.Path.home()/('bidsmith-workflow45-'+rid+'.log')
        raw=''
        for _ in range(5):
            p=subprocess.run(['az','containerapp','job','logs','show','--subscription',SID,'-g',RG,'-n',job,'--execution',ex,'--container','workflow','--tail','100'],text=True,capture_output=True)
            raw=p.stdout+'\n'+p.stderr
            if 'STAGE05_WORKFLOW_SYNTHETIC_PASS' in raw or 'Traceback' in raw:break
            time.sleep(4)
        evidence.write_text(raw);print(raw);print('Evidence:',evidence,flush=True)
        need(state=='Succeeded' and 'STAGE05_WORKFLOW_SYNTHETIC_PASS' in raw,'Synthetic workflow execution/acceptance not confirmed')
        print('WORKFLOW45_SYNTHETIC_ACCEPTED; Stage04 coverage status is above; not customer production acceptance',flush=True)
    finally:
        # Only unique test resources created by this invocation; no shared resource edits.
        failed=[]
        if flags['job']:
            try:rg('containerapp','job','delete','-n',job,'--yes',output='none')
            except Exception as e:failed.append(('job',job,str(e)))
        if flags['queue']:
            try:rg('servicebus','queue','delete','--namespace-name',SB,'-n',queue,output='none')
            except Exception as e:failed.append(('queue',queue,str(e)))
        if role:
            try:az('role','assignment','delete','--ids',role,output='none')
            except Exception as e:failed.append(('role',role,str(e)))
        if flags['identity']:
            try:rg('identity','delete','-n',identity,output='none')
            except Exception as e:failed.append(('identity',identity,str(e)))
        if failed:print('TEMP_RESOURCE_CLEANUP_REQUIRED',json.dumps(failed),flush=True)
        else:print('TEMP_RESOURCE_CLEANUP_PASS',flush=True)

if __name__=='__main__':
    try:run()
    except Exception as e:print('WORKFLOW45_BLOCKED:',e,flush=True);raise SystemExit(1)
