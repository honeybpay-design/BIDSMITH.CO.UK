"""Closed synthetic document workflow: real adapters; no customer/Global AI activation.
API authentication is provided by the existing verified session resolver.
Never take actor identity, scan verdict, ETag, or blob URL from the client.
"""
import hashlib, json, os, re, uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit
from sqlalchemy import text
from fastapi import HTTPException, Request

MAX_BYTES = 8*1024*1024
ACCOUNT = 'stbidsmith93e18288'
BLOB = f'https://{ACCOUNT}.blob.core.windows.net/'
SB = 'https://sb-bidsmith-93e18288.servicebus.windows.net/'
SUB = '73902854-4738-4fc7-9e64-cdd6f8cfb6e3'
# Fixed fixture, generated server-side; never trust a client classification label.
FIXTURE_TEXT = 'BidSmith synthetic integration fixture only.'

def sha(b): return hashlib.sha256(b).hexdigest()
def uid(x): return str(uuid.UUID(str(x)))
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def etag(value):
    if isinstance(value,str) and re.fullmatch(r'"?0x[0-9A-Fa-f]+"?',value): return value.strip('"')
    raise ValueError('Invalid blob ETag')
def path(tenant,file): return f'quarantine/tenants/{uid(tenant)}/{uid(file)}/original.pdf'
def fixture():
    # Tiny deterministic PDF; no user supplied bytes ever flow to candidate CDR.
    stream=f'BT /F1 14 Tf 50 700 Td ({FIXTURE_TEXT}) Tj ET'.encode()
    objs=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>',f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'\nendstream',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    b=bytearray(b'%PDF-1.4\n'); offsets=[0]
    for i,o in enumerate(objs,1): offsets.append(len(b)); b.extend(f'{i} 0 obj\n'.encode()+o+b'\nendobj\n')
    x=len(b); b.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for off in offsets[1:]: b.extend(f'{off:010d} 00000 n \n'.encode())
    b.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode());return bytes(b)

def verdict(uri,tag,rows):
    e=etag(tag); matches=[]
    for row in rows:
        if row.get('Uri')!=uri:continue
        try: matched=etag(row.get('Etag'))==e
        except ValueError:continue
        if matched:matches.append(row)
    if not matches:return 'PENDING',[]
    if any(not x.get('CorrelationId') or not x.get('Finished') for x in matches):return 'BLOCKED',matches
    for x in matches:
        try: require(datetime.fromisoformat(x['Finished'].replace('Z','+00:00')).tzinfo is not None,'Missing UTC offset')
        except (ValueError,TypeError,AttributeError,RuntimeError):return 'BLOCKED',matches
    values={x.get('Verdict') for x in matches}
    return ('CLEAN' if values in ({'No Threat Found'},{'No threats found'}) else 'BLOCKED'),matches

def execute(c,sql,**args):return c.execute(text(sql),args)
def scope(c,tenant,actor=''):
    execute(c,"SELECT set_config('bidsmith.tenant',:t,true),set_config('bidsmith.actor',:a,true)",t=uid(tenant),a=actor)
def membership(c,tenant,actor,write=False):
    require(isinstance(actor,str) and re.fullmatch('[a-f0-9]{64}',actor),'Invalid verified actor')
    scope(c,tenant,actor)
    m=execute(c,'SELECT user_id,role FROM identity.memberships WHERE tenant_id=:t AND active',t=uid(tenant)).mappings().one_or_none()
    if not m or (write and m['role'] not in ('owner','admin','editor')): raise HTTPException(404,'Not found')
    return str(m['user_id'])
def audit(c,t,actor,action,target,details):
    execute(c,'INSERT INTO audit.events(tenant_id,actor_id,action,target,details) VALUES (:t,:a,:action,:target,CAST(:d AS jsonb))',t=t,a=actor,action=action,target=target,d=json.dumps(details))

class Azure:
    def __init__(self,client_id,workspace=None,queue='extraction',http=None,credential=None,scan_credential=None):
        import httpx
        if credential is None:
            from azure.identity import ManagedIdentityCredential
            credential=ManagedIdentityCredential(client_id=client_id)
        self.credential=credential;self.scan_credential=scan_credential or credential;self.http=http or httpx.Client(timeout=30,follow_redirects=False)
        self.workspace=uid(workspace) if workspace else None
        # Dedicated synthetic queue for test; never consume existing production queue in a smoke.
        require(queue=='extraction' or re.fullmatch(r'stage05-smoke-[a-f0-9]{12}',queue),'Unexpected queue')
        self.queue=queue
    def req(self,method,url,audience,headers=None,allowed=(),credential=None,**kwargs):
        h={'Authorization':'Bearer '+(credential or self.credential).get_token(audience+'/.default').token,**(headers or {})}
        r=self.http.request(method,url,headers=h,**kwargs)
        require(200<=r.status_code<300 or r.status_code in allowed,f'{method} {urlsplit(url).hostname}: HTTP {r.status_code}')
        return r
    def upload(self,key,data):
        require(key.startswith('quarantine/tenants/') and data==fixture(),'Only fixed synthetic fixture allowed')
        url=BLOB+key; h={'x-ms-version':'2023-11-03'}
        r=self.req('PUT',url,'https://storage.azure.com',headers={**h,'x-ms-blob-type':'BlockBlob','Content-Type':'application/pdf','If-None-Match':'*'},content=data,allowed=(409,412))
        if r.status_code in (409,412):
            r=self.req('GET',url,'https://storage.azure.com',headers=h)
            require(sha(r.content)==sha(data),'Idempotency key already has different bytes')
        return etag(r.headers.get('etag'))
    def scan(self,key,tag):
        require(self.workspace is not None,'Trusted workspace required')
        # Key generated exclusively from validated UUIDs. Strict URI comparison repeated in gate.
        require(re.fullmatch(r'quarantine/tenants/[a-f0-9-]{36}/[a-f0-9-]{36}/original\.pdf',key),'Invalid blob key')
        uri=BLOB+key
        q=f'StorageMalwareScanningResults | where StorageAccountName == "{ACCOUNT}" and _SubscriptionId =~ "{SUB}" | where ScannedObjectUri == "{uri}" | project Uri=ScannedObjectUri,Etag=ScannedObjectEtag,Verdict=ScanResultType,CorrelationId=tostring(CorrelationId),Finished=tostring(ScanFinishedTimeUtc)'
        data=self.req('POST',f'https://api.loganalytics.azure.com/v1/workspaces/{self.workspace}/query','https://api.loganalytics.io',credential=self.scan_credential,json={'query':q,'timespan':'P2D'}).json()
        require(not data.get('error') and len(data.get('tables',[]))==1,'Incomplete scan query')
        t=data['tables'][0];rows=[dict(zip([c['name'] for c in t['columns']],r)) for r in t['rows']]
        return verdict(uri,tag,rows)
    def read(self,key,tag,expected_hash):
        r=self.req('GET',BLOB+key,'https://storage.azure.com',headers={'x-ms-version':'2023-11-03','If-Match':'"'+etag(tag)+'"'})
        require(etag(r.headers.get('etag'))==etag(tag) and sha(r.content)==expected_hash and r.content==fixture(),'Blob changed or not approved fixture')
        return r.content
    def send(self,event):
        payload={k:uid(event[k]) for k in ('id','tenant_id','file_id')}
        self.req('POST',SB+self.queue+'/messages','https://servicebus.azure.net',headers={'Content-Type':'application/json','BrokerProperties':json.dumps({'MessageId':payload['id']})},json=payload)
    def receive(self):
        r=self.req('POST',SB+self.queue+'/messages/head?timeout=10','https://servicebus.azure.net',allowed=(204,))
        if r.status_code==204:return None
        location=r.headers.get('Location',''); p=urlsplit(location)
        require(p.scheme=='https' and p.netloc==urlsplit(SB).netloc and p.path.startswith('/'+self.queue+'/messages/') and not p.query and not p.fragment,'Unexpected message lock URL')
        obj=r.json();require(isinstance(obj,dict) and set(obj)=={'id','tenant_id','file_id'},'Invalid message envelope')
        return {k:uid(v) for k,v in obj.items()},location
    def settle(self,location):self.req('DELETE',location,'https://servicebus.azure.net')

def accept(engine,azure,tenant,actor,file,data):
    tenant,file=uid(tenant),uid(file)
    # Current acceptance intentionally fixed synthetic only; no uploaded customer data.
    if data!=fixture():raise HTTPException(422,'Only fixed synthetic test document is accepted')
    key=path(tenant,file);digest=sha(data)
    with engine.begin() as c:
        user=membership(c,tenant,actor,True)
        execute(c,'SELECT pg_advisory_xact_lock(hashtextextended(:k,0))',k=tenant+file)
        existing=execute(c,'SELECT sha256 FROM documents.files WHERE tenant_id=:t AND id=:f',t=tenant,f=file).scalar_one_or_none()
        if existing:
            require(existing==digest,'Idempotency conflict');return {'id':file,'accepted':True,'synthetic':True}
        tag=azure.upload(key,data)
        execute(c,'INSERT INTO documents.files(tenant_id,id,blob_key,sha256) VALUES (:t,:f,:k,:h)',t=tenant,f=file,k=key,h=digest)
        execute(c,'INSERT INTO documents.intake(tenant_id,file_id,actor_id,blob_etag,synthetic) VALUES (:t,:f,:u,:e,true)',t=tenant,f=file,u=user,e=tag)
        execute(c,'INSERT INTO workflow.document_outbox(tenant_id,file_id,queue_name) VALUES (:t,:f,:q)',t=tenant,f=file,q=azure.queue)
        audit(c,tenant,user,'document.quarantined',file,{'sha256':digest,'etag':tag,'synthetic':True})
    return {'id':file,'accepted':True,'synthetic':True}

def install(app,engine,actor,mode):
    # Never silently open the existing catalog/closed preview or local auth.
    if mode!='azure' or os.getenv('BIDSMITH_SYNTHETIC_DOCUMENT_API')!='YES':return
    azure=Azure(os.environ['AZURE_CLIENT_ID'])
    @app.post('/v1/tenants/{tenant}/documents/{file}',status_code=202)
    async def upload(tenant:uuid.UUID,file:uuid.UUID,request:Request):
        with engine.begin() as c: who=actor(request,c);membership(c,str(tenant),who,True)
        if request.headers.get('content-type','').split(';')[0]!='application/pdf':raise HTTPException(415,'PDF required')
        data=bytearray()
        async for part in request.stream():
            if len(data)+len(part)>MAX_BYTES:raise HTTPException(413,'File too large')
            data.extend(part)
        from starlette.concurrency import run_in_threadpool
        return await run_in_threadpool(accept,engine,azure,str(tenant),who,str(file),bytes(data))
    @app.get('/v1/tenants/{tenant}/documents/{file}')
    def status(tenant:uuid.UUID,file:uuid.UUID,request:Request):
        with engine.begin() as c:
            who=actor(request,c);membership(c,str(tenant),who)
            row=execute(c,'SELECT state FROM documents.intake WHERE tenant_id=:t AND file_id=:f',t=str(tenant),f=str(file)).scalar_one_or_none()
            if row is None:raise HTTPException(404,'Not found')
            return {'id':str(file),'state':row}

def dispatch(engine,azure,only_event=None):
    # Send while row locked, then record sent_at. Crash between them may duplicate,
    # never lose; worker deduplicates under DB lock. Only send after trusted clean scan.
    with engine.begin() as c:
        event=execute(c,'SELECT id,tenant_id,file_id FROM workflow.document_outbox WHERE sent_at IS NULL AND queue_name=:q AND next_attempt_at<=now() AND (CAST(:only AS uuid) IS NULL OR id=CAST(:only AS uuid)) ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED',only=only_event,q=azure.queue).mappings().first()
        if not event:return 'EMPTY'
        t,f=uid(event['tenant_id']),uid(event['file_id']);scope(c,t)
        row=execute(c,'SELECT i.state,i.blob_etag,f.blob_key FROM documents.intake i JOIN documents.files f ON f.tenant_id=i.tenant_id AND f.id=i.file_id WHERE i.tenant_id=:t AND i.file_id=:f FOR UPDATE OF i',t=t,f=f).mappings().one()
        require(row['state']=='quarantine' and row['blob_key']==path(t,f),'Invalid outbox state')
        state,records=azure.scan(row['blob_key'],row['blob_etag'])
        if state=='PENDING':
            execute(c,"UPDATE workflow.document_outbox SET next_attempt_at=now()+interval '20 seconds' WHERE id=:i",i=str(event['id']))
            return 'PENDING'
        evidence=json.dumps(records)
        execute(c,'UPDATE documents.intake SET scan_evidence=CAST(:e AS jsonb),state=:s WHERE tenant_id=:t AND file_id=:f',e=evidence,s='queued' if state=='CLEAN' else 'blocked',t=t,f=f)
        execute(c,'UPDATE documents.files SET scan_status=:s WHERE tenant_id=:t AND id=:f',s='clean' if state=='CLEAN' else 'blocked',t=t,f=f)
        audit(c,t,None,'document.scan.'+state.lower(),f,{'etag':row['blob_etag'],'correlation_ids':[x['CorrelationId'] for x in records if x.get('CorrelationId')]})
        if state=='CLEAN':azure.send(event)
        execute(c,'UPDATE workflow.document_outbox SET sent_at=now() WHERE id=:i',i=str(event['id']))
        return state

def consume(engine,azure,extract):
    # Short lock, no ack before commit. Durable database state deduplicates delivery.
    received=azure.receive()
    if not received:return 'EMPTY'
    event,lock=received;t,f=event['tenant_id'],event['file_id']
    with engine.begin() as c:
        scope(c,t)
        row=execute(c,'SELECT i.state,i.blob_etag,i.scan_evidence,f.blob_key,f.sha256,f.scan_status FROM documents.intake i JOIN documents.files f ON f.tenant_id=i.tenant_id AND f.id=i.file_id JOIN workflow.document_outbox o ON o.tenant_id=i.tenant_id AND o.file_id=i.file_id WHERE i.tenant_id=:t AND i.file_id=:f AND o.id=:i AND o.queue_name=:q AND o.sent_at IS NOT NULL FOR UPDATE OF i',t=t,f=f,i=event['id'],q=azure.queue).mappings().one_or_none()
        require(row is not None,'No matching durable outbox event')
        if row['state']!='processed':
            require(row['state']=='queued' and row['scan_status']=='clean' and row['blob_key']==path(t,f),'Not clean and queued')
            require(verdict(BLOB+row['blob_key'],row['blob_etag'],row['scan_evidence'])[0]=='CLEAN','Missing trusted scan evidence')
            data=azure.read(row['blob_key'],row['blob_etag'],row['sha256'])
            # Adapter deliberately synthetic only, no Global AI or arbitrary parsing.
            result=extract(data,t,f);require(result.get('original_sha256')==row['sha256'] and result.get('synthetic') is True,'Extraction provenance mismatch')
            execute(c,'INSERT INTO documents.extractions(tenant_id,file_id,engine,engine_version,content) VALUES (:t,:f,:e,:v,CAST(:d AS jsonb))',t=t,f=f,e='synthetic-reconstruction',v='1',d=json.dumps(result))
            for page in result.get('pages',[]):
                require(isinstance(page.get('page'),int) and page['page']>0 and isinstance(page.get('text'),str) and page['text'],'Invalid page evidence')
                execute(c,'INSERT INTO evidence.items(tenant_id,file_id,locator,claim) VALUES (:t,:f,:l,:v)',t=t,f=f,l='page:'+str(page['page']),v=page['text'])
            execute(c,'UPDATE documents.files SET cdr_status=\'sanitised\' WHERE tenant_id=:t AND id=:f',t=t,f=f)
            execute(c,'UPDATE documents.intake SET state=\'processed\' WHERE tenant_id=:t AND file_id=:f',t=t,f=f)
            audit(c,t,None,'document.synthetic.processed',f,{'original_sha256':row['sha256'],'derived_sha256':result['derived_sha256']})
    azure.settle(lock)
    return 'PROCESSED'
