"""Private Azure synthetic end-to-end acceptance of the newly connected workflow.
No external customer files; no global model calls. Admin token only for migration/fixtures.
"""
import hashlib,json,os,pathlib,sys,time,uuid
from sqlalchemy import create_engine,event,text
from sqlalchemy.engine import URL
from sqlalchemy.exc import DBAPIError
from fastapi import HTTPException
from azure.identity import ManagedIdentityCredential
import psycopg
from psycopg import sql
from backend import document_workflow as w
from pipelines.fts_coverage import inspect

ROOT=pathlib.Path(__file__).resolve().parents[2]
SCOPE='https://ossrdbms-aad.database.windows.net/.default'
API='id-bidsmith-api';WORK='id-bidsmith-worker'
def u():return str(uuid.uuid4())
def ok(b,m):
    if not b:raise RuntimeError(m)
def connect_admin(token):
    return psycopg.connect(host=os.environ['PGHOST'],dbname='bidsmith',user=os.environ['PGADMIN'],password=token,sslmode='verify-full',sslrootcert='/etc/ssl/certs/ca-certificates.crt',connect_timeout=15)
def engine(role,client):
    cred=ManagedIdentityCredential(client_id=client)
    eng=create_engine(URL.create('postgresql+psycopg',username=role,host=os.environ['PGHOST'],database='bidsmith',query={'sslmode':'verify-full','sslrootcert':'/etc/ssl/certs/ca-certificates.crt','connect_timeout':'15'}),pool_pre_ping=True,pool_recycle=900)
    @event.listens_for(eng,'do_connect')
    def auth(dialect,rec,args,kwargs):kwargs['password']=cred.get_token(SCOPE).token
    return eng

def migrate_and_seed():
    token=os.environ.pop('PGADMIN_TOKEN'); tenants=[u(),u()]; users=[u(),u(),u()]; subjects=[u(),u(),u()]; issuer='urn:bidsmith:synthetic-test'
    data=(ROOT/'database/migrations/002_document_workflow.sql').read_bytes(); digest=hashlib.sha256(data).hexdigest()
    with connect_admin(token) as c:
        c.execute('SELECT pg_advisory_xact_lock(72202704)')
        for r in (API,WORK):
            v=c.execute("SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR pg_has_role(rolname,'azure_pg_admin','MEMBER') FROM pg_roles WHERE rolname=%s",(r,)).fetchone();ok(v==(False,),'Missing or elevated runtime identity')
        first=c.execute("SELECT 1 FROM bidsmith_meta.migrations WHERE version='001_cdm'").fetchone();ok(first is not None,'Stage04 migration not found')
        old=c.execute("SELECT sha256 FROM bidsmith_meta.migrations WHERE version='002_document_workflow'").fetchone()
        if old is None:
            c.execute(data.decode(),prepare=False)
            c.execute("INSERT INTO bidsmith_meta.migrations(version,sha256) VALUES ('002_document_workflow',%s)",(digest,))
        else:ok(old[0]==digest,'Existing migration checksum differs')
        # Temporary INSERT policies only in this transaction; no enduring admin bypass.
        admin=c.execute('SELECT current_user').fetchone()[0]
        tables=[('identity','organisations'),('identity','users'),('identity','memberships')]
        for a,b in tables:c.execute(sql.SQL('CREATE POLICY bs_smoke_seed_once ON {} FOR INSERT TO {} WITH CHECK (true)').format(sql.Identifier(a,b),sql.Identifier(admin)))
        for t in tenants:c.execute('INSERT INTO identity.organisations(id,name) VALUES (%s,%s)',(t,'Synthetic Stage05 '+t))
        for id,sub in zip(users,subjects):c.execute('INSERT INTO identity.users(id,issuer,subject) VALUES (%s,%s,%s)',(id,issuer,sub))
        for t,id,role in [(tenants[0],users[0],'owner'),(tenants[1],users[1],'owner'),(tenants[0],users[2],'viewer')]:c.execute('INSERT INTO identity.memberships(tenant_id,user_id,role) VALUES (%s,%s,%s)',(t,id,role))
        for a,b in tables:c.execute(sql.SQL('DROP POLICY bs_smoke_seed_once ON {}').format(sql.Identifier(a,b)))
        count=c.execute("SELECT count(*) FROM pg_class WHERE oid IN ('documents.intake'::regclass,'workflow.document_outbox'::regclass) AND relrowsecurity AND relforcerowsecurity").fetchone()[0];ok(count==2,'RLS not forced')
    del token
    print('DOCUMENT_CDM_MIGRATION_PASS forced_rls=2',flush=True)
    actors=[hashlib.sha256((issuer+'|'+s).encode()).hexdigest() for s in subjects]
    return tenants,actors

def denied(fn,label):
    try:fn()
    except HTTPException as e:ok(e.status_code in (401,403,404,422),label+' wrong rejection');return
    raise RuntimeError(label+' unexpectedly allowed')
def reject_sql(eng,statement,params):
    try:
        with eng.begin() as c:c.execute(text(statement),params)
    except DBAPIError as e:
        ok(getattr(e.orig,'sqlstate',None)=='42501','Unexpected SQL failure, not authorization');return
    raise RuntimeError('Unauthorized SQL operation succeeded')

def run():
    ok(os.environ.get('BIDSMITH_SYNTHETIC_INTEGRATION')=='YES','Only synthetic execution')
    tenants,actors=migrate_and_seed();t,b=tenants;a,other,viewer=actors;f=u()
    api=engine(API,os.environ['API_CLIENT']);work=engine(WORK,os.environ['WORK_CLIENT'])
    ac=w.Azure(os.environ['API_CLIENT'],queue=os.environ['SMOKE_QUEUE'])
    wc=w.Azure(os.environ['WORK_CLIENT'],workspace=os.environ['WORKSPACE_ID'],queue=os.environ['SMOKE_QUEUE'],scan_credential=ManagedIdentityCredential(client_id=os.environ['SCAN_CLIENT']))
    with work.begin() as c:
        report=inspect(c)
    print('STAGE04_DATASET_COVERAGE '+json.dumps({k:v for k,v in report.items() if k not in ('gaps','recent_7d')})+' recent_7d_complete='+str(report['recent_7d']['complete']),flush=True)
    print('STAGE04_COVERAGE_PASS' if report['complete'] else 'STAGE04_COVERAGE_PENDING',flush=True)
    # Membership lookup and actual database RLS; actor hashes simulate prior verified sessions.
    denied(lambda:w.accept(api,ac,b,a,u(),w.fixture()),'cross-tenant upload')
    denied(lambda:w.accept(api,ac,t,viewer,u(),w.fixture()),'viewer upload')
    denied(lambda:w.accept(api,ac,t,a,u(),b'%PDF-unapproved'),'unapproved bytes')
    first=w.accept(api,ac,t,a,f,w.fixture());ok(first['accepted'],'Upload not accepted')
    ok(w.accept(api,ac,t,a,f,w.fixture())==first,'Idempotent upload changed')
    with api.begin() as c:
        w.membership(c,b,other)
        n=w.execute(c,'SELECT count(*) FROM documents.files WHERE tenant_id=:t AND id=:f',t=t,f=f).scalar_one();ok(n==0,'Cross-tenant document leaked')
    reject_sql(api,"UPDATE documents.files SET scan_status='clean' WHERE tenant_id=:t AND id=:f",{'t':t,'f':f})
    reject_sql(api,'DELETE FROM audit.events WHERE tenant_id=:t',{'t':t})
    with work.begin() as c:
        n=w.execute(c,'SELECT count(*) FROM documents.files WHERE tenant_id=:t AND id=:f',t=t,f=f).scalar_one();ok(n==0,'Worker without tenant context can read file')
        event_id=str(w.execute(c,'SELECT id FROM workflow.document_outbox WHERE tenant_id=:t AND file_id=:f',t=t,f=f).scalar_one())
    print('TENANT_DATABASE_ISOLATION_PASS two_tenants; viewer_denied; scan_update_denied; audit_delete_denied',flush=True)
    print('SYNTHETIC_UPLOAD_OUTBOX_PASS document_id='+f,flush=True)
    # Scan log may be delayed. No Blob tags, no forged verdicts, no OCR before CLEAN.
    for i in range(28):
        try: state=w.dispatch(work,wc,only_event=event_id)
        except Exception as e:
            # Temporary identity role propagation; only retry Azure access failures.
            if i<15 and 'HTTP 403' in str(e):state='PENDING_LOG_RBAC'
            else:raise
        if state=='CLEAN':break
        ok(state in ('PENDING','EMPTY','PENDING_LOG_RBAC'),'Scan gate blocked: '+state)
        print('SCAN_GATE_PENDING',flush=True);time.sleep(21)
    else:raise RuntimeError('Trusted scan unavailable; quarantine remains closed')
    print('DOCUMENT_SCAN_OUTBOX_DISPATCH_PASS',flush=True)
    # Existing vetted synthetic CDR/OCR adapter. Fresh fixture, not old smoke re-run.
    sys.path.insert(0,'/app/stage05');import document_pipeline as lab
    os.environ['BOOT_CLIENT']=os.environ['WORK_CLIENT']
    labazure=lab.Azure()
    def extract(data,tenant,file):
        ok(data==w.fixture(),'Not fixed fixture')
        derived,manifest=lab.reconstruct(data)
        key=f'derived/tenants/{tenant}/{file}/{manifest["derived_sha256"]}.pdf'
        # Content-addressed derivative and exact SHA readback; existing blob is safe to reuse.
        r=wc.req('PUT',w.BLOB+key,'https://storage.azure.com',headers={'x-ms-version':'2023-11-03','x-ms-blob-type':'BlockBlob','Content-Type':'application/pdf','If-None-Match':'*'},content=derived,allowed=(409,412))
        r=wc.req('GET',w.BLOB+key,'https://storage.azure.com',headers={'x-ms-version':'2023-11-03'});ok(w.sha(r.content)==manifest['derived_sha256'],'Derivative readback mismatch')
        scope='lab-'+hashlib.sha256((tenant+file).encode()).hexdigest()[:32]
        pages=lab.page_evidence(labazure.ocr(derived),manifest,scope)
        ok(len(pages)==1 and 'synthetic integration fixture' in pages[0]['text'].lower(),'Expected OCR evidence missing')
        return {**manifest,'synthetic':True,'derived_blob_key':key,'pages':[{'page':p['page'],'text':p['text']} for p in pages]}
    def receive_until(extractor):
        for _ in range(5):
            state=w.consume(work,wc,extractor)
            if state!='EMPTY':return state
        return 'EMPTY'
    ok(receive_until(extract)=='PROCESSED','Service Bus processing failed')
    # Replay same event to test durable deduplication (no second OCR call).
    wc.send({'id':event_id,'tenant_id':t,'file_id':f})
    def forbidden(*args):raise RuntimeError('Duplicate message invoked extraction')
    ok(receive_until(forbidden)=='PROCESSED','Duplicate settlement failed')
    with work.begin() as c:
        w.scope(c,t)
        x=w.execute(c,'SELECT count(*) FROM documents.extractions WHERE tenant_id=:t AND file_id=:f',t=t,f=f).scalar_one()
        e=w.execute(c,'SELECT count(*) FROM evidence.items WHERE tenant_id=:t AND file_id=:f',t=t,f=f).scalar_one();ok(x==1 and e==1,'Duplicate or missing CDM evidence')
    with api.begin() as c:
        w.membership(c,t,a)
        state=w.execute(c,'SELECT state FROM documents.intake WHERE tenant_id=:t AND file_id=:f',t=t,f=f).scalar_one();ok(state=='processed','Status readback failed')
    print('STAGE05_WORKFLOW_SYNTHETIC_PASS upload_cdm_scan_servicebus_cdr_ocr_evidence_duplicate_replay',flush=True)
    print('NOT_PRODUCTION_ACCEPTANCE: actual Entra login, hostile PDF sandbox, retention, customer AI governance and production index/workers still gated',flush=True)

if __name__=='__main__':run()
