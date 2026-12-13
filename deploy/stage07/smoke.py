"""Private integration smoke; test sessions only, no real login or AI/OCR calls."""
import os,uuid,hashlib,json,pathlib
from fastapi import FastAPI,HTTPException,Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,event,text
from sqlalchemy.engine import URL
from sqlalchemy.exc import DBAPIError
from azure.identity import ManagedIdentityCredential
import psycopg
from psycopg import sql
from backend import workspace_review as r,document_workflow as w,ai_orchestration as ai
from backend.app import app as closed_app,protections,ORIGIN
from deploy.stage06.smoke import read_evidence
ROOT=pathlib.Path(__file__).resolve().parents[2]
SCOPE='https://ossrdbms-aad.database.windows.net/.default'
API='id-bidsmith-api';WORK='id-bidsmith-worker'
def u():return str(uuid.uuid4())
def ok(b,m):
    if not b:raise RuntimeError(m)
def engine(role,client):
    cred=ManagedIdentityCredential(client_id=client)
    eng=create_engine(URL.create('postgresql+psycopg',username=role,host=os.environ['PGHOST'],database='bidsmith',query={'sslmode':'verify-full','sslrootcert':'/etc/ssl/certs/ca-certificates.crt','connect_timeout':'15'}),pool_pre_ping=True,pool_recycle=900)
    @event.listens_for(eng,'do_connect')
    def auth(dialect,rec,args,kwargs):kwargs['password']=cred.get_token(SCOPE).token
    return eng

def migrate_and_seed(t):
    token=os.environ.pop('PGADMIN_TOKEN');b=u(); users={k:u() for k in ('author','reviewer','viewer','other')};subjects={k:u() for k in users};issuer='urn:bidsmith:synthetic-stage07'
    data=(ROOT/'database/migrations/003_workspace_review.sql').read_bytes();digest=hashlib.sha256(data).hexdigest()
    with psycopg.connect(host=os.environ['PGHOST'],dbname='bidsmith',user=os.environ['PGADMIN'],password=token,sslmode='verify-full',sslrootcert='/etc/ssl/certs/ca-certificates.crt',connect_timeout=15) as c:
        c.execute('SELECT pg_advisory_xact_lock(72202704)')
        for role in (API,WORK):
            ok(c.execute("SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR pg_has_role(rolname,'azure_pg_admin','MEMBER') FROM pg_roles WHERE rolname=%s",(role,)).fetchone()==(False,),'Elevated runtime')
        ok(c.execute("SELECT 1 FROM bidsmith_meta.migrations WHERE version='002_document_workflow'").fetchone(),'Stage05 migration missing')
        old=c.execute("SELECT sha256 FROM bidsmith_meta.migrations WHERE version='003_workspace_review'").fetchone()
        if old is None:
            c.execute(data.decode(),prepare=False);c.execute("INSERT INTO bidsmith_meta.migrations(version,sha256) VALUES ('003_workspace_review',%s)",(digest,))
        else:ok(old[0]==digest,'Migration checksum mismatch')
        admin=c.execute('SELECT current_user').fetchone()[0]
        tables=[('identity','organisations'),('identity','users'),('identity','memberships')]
        for a,z in tables:c.execute(sql.SQL('CREATE POLICY bs_stage07_seed_once ON {} FOR INSERT TO {} WITH CHECK (true)').format(sql.Identifier(a,z),sql.Identifier(admin)))
        c.execute('INSERT INTO identity.organisations(id,name) VALUES (%s,%s)',(b,'Synthetic Stage07 '+b))
        for k,id in users.items():c.execute('INSERT INTO identity.users(id,issuer,subject) VALUES (%s,%s,%s)',(id,issuer,subjects[k]))
        for tenant,k,role in [(t,'author','reviewer'),(t,'reviewer','reviewer'),(t,'viewer','viewer'),(b,'other','reviewer')]:c.execute('INSERT INTO identity.memberships(tenant_id,user_id,role) VALUES (%s,%s,%s)',(tenant,users[k],role))
        for a,z in tables:c.execute(sql.SQL('DROP POLICY bs_stage07_seed_once ON {}').format(sql.Identifier(a,z)))
        ok(c.execute("SELECT count(*) FROM pg_class WHERE oid IN ('workflow.review_cases'::regclass,'workflow.review_snapshots'::regclass,'workflow.review_decisions'::regclass) AND relrowsecurity AND relforcerowsecurity").fetchone()==(3,),'RLS not forced')
    del token
    print('STAGE07_MIGRATION_PASS forced_rls=3',flush=True)
    return b,users,{k:hashlib.sha256((issuer+'|'+s).encode()).hexdigest() for k,s in subjects.items()}

def complete(t,changed=False):
    # Explicit simulated complete corpus, not evidence from live Astra/Terra.
    ev=[dict(id='fixture:'+k+(':v2' if changed else ''),task=k,quote=v,source_sha256=hashlib.sha256(('fixture:'+v).encode()).hexdigest(),derived_sha256=hashlib.sha256(('derived:'+v).encode()).hexdigest(),page=1) for k,v in ai.TASKS.items()]
    draft={'answers':[dict(task=x['task'],status='supported',evidence_id=x['id'],quote=x['quote']) for x in ev]}
    return ai.snapshot(t,draft,ev,{'verdict':'PASS','tasks':{k:'PASS' for k in ai.TASKS}})

def deny_sql(eng,statement,params):
    try:
        with eng.begin() as c:c.execute(text(statement),params)
    except DBAPIError as e:ok(getattr(e.orig,'sqlstate',None)=='42501','Not an authorization error');return
    raise RuntimeError('Unexpected permission')

def run():
    ok(os.environ.get('BIDSMITH_STAGE07_SYNTHETIC')=='YES','Only synthetic execution')
    api=engine(API,os.environ['API_CLIENT']);work=engine(WORK,os.environ['WORK_CLIENT'])
    tenant,ev,ocr=read_evidence(work)
    # Reuse actual Stage06 manifest; verify exact known hash and provenance before publishing.
    runid=ai.uid(os.environ['STAGE06_RUN']);az=w.Azure(os.environ['WORK_CLIENT']);key=f'evidence/stage06/synthetic/{runid}/manifest.json'
    raw=az.req('GET',w.BLOB+key,'https://storage.azure.com',headers={'x-ms-version':'2023-11-03'}).content
    ok(w.sha(raw)==os.environ['STAGE06_MANIFEST_SHA'],'Stage06 manifest hash mismatch')
    m=json.loads(raw);ok(m['run_id']==runid and m['tenant_id']==tenant and m['synthetic'] is True and m['status']=='synthetic_pass' and m['ocr_text_sha256']==ocr,'Stage06 provenance mismatch')
    snap=r.checked(m['snapshot']);ok(snap['evidence']==ai.evidence_set(ev) and snap['gate']=='BLOCKED','Expected missing evidence gate')
    print('STAGE07_STAGE06_MANIFEST_REUSE_PASS',flush=True)
    other,users,actors=migrate_and_seed(tenant)
    blocked,case=u(),u(); s=complete(tenant)
    r.publish(work,tenant,blocked,users['author'],'stage06-evidence',snap)
    ok(r.publish(work,tenant,case,users['author'],'deterministic-fixture',s)==1,'Publish failed')
    ok(r.publish(work,tenant,case,users['author'],'deterministic-fixture',s)==1,'Duplicate publish changed version')
    # Actual HTTP, real DB API identity. Test-only cookie resolver, never in deployed app.
    test=FastAPI();test.middleware('http')(protections)
    def resolve(req:Request):
        k=req.cookies.get('stage07-test-persona')
        if k not in actors:raise HTTPException(401,'Sign in required')
        return actors[k]
    r.routes(test,api,resolve)
    def client(k=None):return TestClient(test,base_url=ORIGIN,headers={'Origin':ORIGIN},cookies={'stage07-test-persona':k} if k else {})
    path=f'/v1/tenants/{tenant}/review-cases'; path2=f'/v1/tenants/{other}/review-cases'; rev=client('reviewer'); author=client('author'); viewer=client('viewer')
    def decision(c,k,s,version=1,value='approve',**kwargs):return c.post(path+'/'+k+'/decision',json={'version':version,'snapshot_sha256':s['snapshot_sha256'],'decision':value},**kwargs)
    ok(client().get(path).status_code==401,'Unauthenticated access')
    ok(rev.get('/v1/review-workspace/memberships').json()['items']==[{'tenant_id':tenant,'role':'reviewer'}],'Membership discovery failed')
    ok(client('other').get(path).status_code==404 and rev.get(path2).status_code==404,'Cross tenant allowed')
    ok(decision(author,case,s).status_code==403 and decision(viewer,case,s).status_code==403,'Reviewer role bypass')
    ok(decision(rev,case,s,headers={'Origin':'https://evil.invalid'}).status_code==403,'CSRF bypass')
    ok(decision(rev,blocked,snap).status_code==409,'Blocked snapshot approved')
    ok(decision(rev,case,s).status_code==200,'Independent approval failed')
    ok(decision(rev,case,s).status_code==409,'Duplicate approval')
    with TestClient(test,base_url=ORIGIN,cookies={'stage07-test-persona':'reviewer'}) as fresh:
        items=fresh.get(path).json()['items'];ok(next(x for x in items if x['id']==case)['decision']=='approve','Approval not durable')
    s2=complete(tenant,True);ok(r.publish(work,tenant,case,users['author'],'deterministic-fixture',s2)==2,'New version failed')
    ok(decision(rev,case,s).status_code==409,'Stale approval allowed')
    items=rev.get(path).json()['items'];current=next(x for x in items if x['id']==case);ok(current['version']==2 and current['decision'] is None and not current['production_export_allowed'],'Old decision leaked to new version')
    ok(decision(rev,case,s2,2,'reject').status_code==200,'Independent rejection failed')
    deny_sql(api,'UPDATE workflow.review_snapshots SET gate=\'HUMAN_REVIEW_REQUIRED\' WHERE tenant_id=:t',{'t':tenant})
    deny_sql(api,'DELETE FROM workflow.review_decisions WHERE tenant_id=:t',{'t':tenant})
    deny_sql(work,'UPDATE workflow.review_snapshots SET gate=\'BLOCKED\' WHERE tenant_id=:t',{'t':tenant})
    deny_sql(api,'DELETE FROM audit.events WHERE tenant_id=:t',{'t':tenant})
    print('STAGE07_HTTP_REVIEW_RLS_PASS durable_versioning independent_review blocked_approval stale_version csrf append_only',flush=True)
    # Closed image must not serve review APIs; Vite bundle must include typed component.
    with TestClient(closed_app) as c:
        ok(c.get('/health/live').json()['production_ready'] is False,'Closed health incorrect')
        ok(c.get('/v1/review-workspace/memberships').status_code==404,'Closed route exposed')
        ok(c.get('/workspace').status_code==200,'Workspace HTML unavailable')
    dist=pathlib.Path('/app/web/dist');ok(any('Approve exact version' in p.read_text(errors='replace') for p in (dist/'assets').glob('*.js')),'Evidence review not built')
    print('STAGE07_WEB_BUILD_CLOSED_GATE_PASS',flush=True)
    print('STAGE07_SYNTHETIC_WORKSPACE_PASS',flush=True)
    print('NOT_PRODUCTION_ACCEPTANCE: actual Entra authentication, customer document CDR, worker deployment, complete TypeScript migration, legal policies, production indexing and exports still gated',flush=True)
if __name__=='__main__':run()
