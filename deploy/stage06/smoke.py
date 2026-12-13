"""Live Stage06 synthetic gate; reuse the exact accepted Stage05 CDM document.
No database migration, customer upload, embedding, OCR, or export.
"""
import json,os,uuid,re,hashlib
from sqlalchemy import create_engine,event
from sqlalchemy.engine import URL
from azure.identity import ManagedIdentityCredential
import httpx
from backend import document_workflow as w
from backend import ai_orchestration as m

FILE='f879aea6-31b0-4f9e-af14-ab19e1b888c6'
SCOPE='https://ossrdbms-aad.database.windows.net/.default'

def read_evidence(engine):
    with engine.begin() as c:
        m.need(w.execute(c,'SELECT count(*) FROM documents.files WHERE id=:f',f=FILE).scalar_one()==0,'No-context file isolation failed')
        row=w.execute(c,"SELECT tenant_id,queue_name FROM workflow.document_outbox WHERE file_id=:f AND sent_at IS NOT NULL",f=FILE).mappings().one()
        tenant=m.uid(row['tenant_id']);m.need(re.fullmatch('stage05-smoke-[a-f0-9]{12}',row['queue_name']) is not None,'Not accepted synthetic queue')
        w.scope(c,str(uuid.uuid4()))
        m.need(w.execute(c,'SELECT count(*) FROM evidence.items WHERE file_id=:f',f=FILE).scalar_one()==0,'Cross-tenant evidence leaked')
        w.scope(c,tenant)
        file=w.execute(c,"SELECT f.sha256,f.blob_key,f.scan_status,f.cdr_status,i.synthetic,i.state,i.blob_etag,i.scan_evidence FROM documents.files f JOIN documents.intake i ON (f.tenant_id,f.id)=(i.tenant_id,i.file_id) WHERE f.tenant_id=:t AND f.id=:f",t=tenant,f=FILE).mappings().one()
        m.need(file['synthetic'] is True and file['state']=='processed' and file['scan_status']=='clean' and file['cdr_status']=='sanitised' and file['sha256']==w.sha(w.fixture()) and file['blob_key']==w.path(tenant,FILE),'Accepted synthetic document not found')
        m.need(w.verdict(w.BLOB+file['blob_key'],file['blob_etag'],file['scan_evidence'])[0]=='CLEAN','Scan attestation missing')
        x=w.execute(c,'SELECT content FROM documents.extractions WHERE tenant_id=:t AND file_id=:f',t=tenant,f=FILE).scalar_one()
        e=w.execute(c,'SELECT id,locator,claim FROM evidence.items WHERE tenant_id=:t AND file_id=:f',t=tenant,f=FILE).mappings().one()
        m.need(x['synthetic'] is True and x['original_sha256']==file['sha256'] and m.hex64(x['derived_sha256']) and e['locator']=='page:1','Provenance mismatch')
        m.need(len(x['pages'])==1 and x['pages'][0]['page']==1 and x['pages'][0]['text']==e['claim'],'CDM extraction mismatch')
        # Never pass arbitrary DB content to Global models. Canonicalize only the known exact fixture.
        norm=lambda s:' '.join(s.split()).rstrip('.').casefold()
        m.need(norm(e['claim'])==norm(m.SOURCE_TEXT),'OCR not the approved fixed fixture')
        evidence=[{'id':str(e['id']),'task':'fixture','quote':m.SOURCE_TEXT,'source_sha256':file['sha256'],'derived_sha256':x['derived_sha256'],'page':1}]
        return tenant,evidence,hashlib.sha256(e['claim'].encode()).hexdigest()

def persist(engine,azure,tenant,run,record):
    b=m.canonical(record).encode();key=f'evidence/stage06/synthetic/{run}/manifest.json';url=w.BLOB+key
    azure.req('PUT',url,'https://storage.azure.com',headers={'x-ms-version':'2023-11-03','x-ms-blob-type':'BlockBlob','Content-Type':'application/json','If-None-Match':'*'},content=b)
    read=azure.req('GET',url,'https://storage.azure.com',headers={'x-ms-version':'2023-11-03'})
    m.need(w.sha(read.content)==w.sha(b),'Audit manifest readback failed')
    with engine.begin() as c:
        w.scope(c,tenant)
        w.audit(c,tenant,None,'ai.synthetic.stage06',run,{'status':record['status'],'manifest_key':key,'manifest_sha256':w.sha(b),'policy_version':m.POLICY_VERSION,'calls':len(record['traces'])})
    print('AI_AUDIT_MANIFEST_PASS sha256='+w.sha(b),flush=True)

def run():
    m.need(os.environ.get('BIDSMITH_STAGE06_SYNTHETIC')=='YES','Only approved synthetic run')
    credential=ManagedIdentityCredential(client_id=os.environ['WORK_CLIENT'])
    eng=create_engine(URL.create('postgresql+psycopg',username='id-bidsmith-worker',host=os.environ['PGHOST'],database='bidsmith',query={'sslmode':'verify-full','sslrootcert':'/etc/ssl/certs/ca-certificates.crt','connect_timeout':'15'}),pool_pre_ping=True,pool_recycle=900)
    @event.listens_for(eng,'do_connect')
    def auth(dialect,rec,args,kwargs):kwargs['password']=credential.get_token(SCOPE).token
    tenant,evidence,ocr_hash=read_evidence(eng)
    print('STAGE06_CDM_EVIDENCE_SCOPE_PASS',flush=True)
    rid=str(uuid.uuid4());model=m.Foundry(credential,httpx.Client(timeout=120,follow_redirects=False));azure=w.Azure(os.environ['WORK_CLIENT'],credential=credential)
    record={'run_id':rid,'tenant_id':tenant,'file_id':FILE,'synthetic':True,'ocr_text_sha256':ocr_hash,'policy_version':m.POLICY_VERSION,'prompt_version':m.PROMPT_VERSION,'git_commit':os.environ['SOURCE_COMMIT'],'status':'failed','traces':model.traces}
    try:
        s,traces=m.orchestrate(tenant,evidence,model)
        m.need(model.count==2 and m.review_ok(s['ai_review']),'Astra review did not pass')
        m.need(s['gate']=='BLOCKED' and s['mandatory_missing']==['deadline','insurance'],'Missing mandatory evidence must block')
        print('TERRA_DRAFT_AND_ASTRA_REVIEW_PASS',flush=True)
        for trace in traces:print('AI_TRACE '+json.dumps({k:trace[k] for k in ('deployment','status','usage','input_sha256','output_sha256')}),flush=True)
        try:m.approval(s,reviewer=str(uuid.uuid4()),author=str(uuid.uuid4()),role='reviewer',decision='approve',expected_hash=s['snapshot_sha256'])
        except ValueError:pass
        else:raise RuntimeError('Blocked snapshot could be approved')
        print('MANDATORY_EVIDENCE_AND_HUMAN_APPROVAL_DENIAL_PASS',flush=True)
        record.update({'status':'synthetic_pass','snapshot':s,'production_export_allowed':False})
    except Exception as e:
        record['failure_type']=type(e).__name__
        persist(eng,azure,tenant,rid,record)
        raise
    persist(eng,azure,tenant,rid,record)
    print('STAGE06_SYNTHETIC_ORCHESTRATION_PASS run='+rid,flush=True)
    print('NOT_PRODUCTION_ACCEPTANCE: actual reviewer authentication and durable approval lifecycle, policy version approval, AI data governance and production workers pending',flush=True)

if __name__=='__main__':run()
