"""BidSmith foundation: explicit sandbox or closed Azure pilot; no AI claims."""
import os, json, time, secrets, hashlib, base64, re, uuid, logging
logging.basicConfig(level=logging.INFO,format='%(levelname)s %(name)s %(message)s')
log=logging.getLogger('bidsmith')
from pathlib import Path
from urllib.parse import urlsplit
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Literal
import httpx, jwt
from fastapi import FastAPI, Request, HTTPException, Response, Query
from fastapi.responses import RedirectResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import create_engine, MetaData, Table, Column, String, Text, BigInteger, Uuid, select, insert, update, delete, event, text
from backend.entra_auth import (validate_config, validate_discovery_document, validate_claims, build_authorization_url)

ROOT=Path(__file__).parent
MODE=os.getenv('BIDSMITH_MODE','closed')
ORIGIN=os.getenv('PUBLIC_ORIGIN','http://127.0.0.1:8000').rstrip('/')
OIDC=os.getenv('OIDC_DISCOVERY_URL','')
CLIENT=os.getenv('OIDC_CLIENT_ID','')
SECRET=os.getenv('OIDC_CLIENT_SECRET','')
TENANT_ID=os.getenv('ENTRA_TENANT_ID','').strip().lower()
TENANT_DOMAIN=os.getenv('ENTRA_TENANT_DOMAIN','').strip().lower()
USER_FLOW=os.getenv('ENTRA_USER_FLOW','').strip()
VAULT=os.getenv('KEY_VAULT_URL','').rstrip('/')
STRIPE_KEY=os.getenv('STRIPE_SECRET_KEY','').strip()
STRIPE_WEBHOOK=os.getenv('STRIPE_WEBHOOK_SECRET','').strip()
COOKIE='bs_session'
# No cloud SQLite fallback. Closed mode exposes only public sample data and health.
engine=None
if MODE=='local':
    if urlsplit(ORIGIN).hostname not in ('127.0.0.1','localhost'): raise RuntimeError('Local mode requires loopback')
    engine=create_engine('sqlite:///'+os.getenv('LOCAL_DB',str(ROOT/'sandbox.sqlite')),connect_args={'check_same_thread':False})
elif MODE in ('azure','catalog'):
    from sqlalchemy.engine import URL
    from azure.identity import ManagedIdentityCredential
    host=os.environ['PGHOST']; user=os.environ['PGUSER']; identity=os.environ['AZURE_CLIENT_ID']
    credential=ManagedIdentityCredential(client_id=identity)
    def kv_secret(name):
        kv_token=credential.get_token('https://vault.azure.net/.default').token
        r=httpx.get(f'{VAULT}/secrets/{name}',params={'api-version':'7.4'},headers={'Authorization':f'Bearer {kv_token}'},timeout=15)
        r.raise_for_status(); return r.json()['value']
    if MODE=='azure' and VAULT and (not STRIPE_KEY or not STRIPE_WEBHOOK):
        # Billing secrets are optional at startup: if absent, billing
        # endpoints return 503 and the rest of the app still runs.
        for _name,_attr in (('stripe-secret-key','STRIPE_KEY'),('stripe-webhook-secret','STRIPE_WEBHOOK')):
            if not globals()[_attr]:
                try: globals()[_attr]=kv_secret(_name).strip()
                except Exception: log.warning('key vault secret %s unavailable; billing endpoint disabled',_name)
    if MODE=='azure' and not STRIPE_KEY:
        # Billing stays disabled (503 'Billing is not configured yet') until
        # a Stripe secret key is supplied either as the STRIPE_SECRET_KEY
        # env var or as Key Vault secret 'stripe-secret-key' (plus
        # 'stripe-webhook-secret' / STRIPE_WEBHOOK_SECRET for webhooks).
        log.warning('stripe secret key not configured (env STRIPE_SECRET_KEY or key vault stripe-secret-key); billing disabled')
    if MODE=='azure' and not SECRET and VAULT:
        # Container Apps Key Vault secret references cannot fetch from this
        # private vault; the app reads it at startup via the private endpoint
        # using its managed identity instead. Value is never logged.
        kv_token=credential.get_token('https://vault.azure.net/.default').token
        kv_response=httpx.get(f'{VAULT}/secrets/oidc-client-secret',params={'api-version':'7.4'},headers={'Authorization':f'Bearer {kv_token}'},timeout=15)
        kv_response.raise_for_status()
        SECRET=kv_response.json()['value']
    if MODE=='azure':
        if not (ORIGIN.startswith('https://') and CLIENT and SECRET and TENANT_ID and TENANT_DOMAIN and USER_FLOW): raise RuntimeError('Azure requires HTTPS, External ID tenant, user flow and confidential-client credentials')
        validate_config(TENANT_ID,TENANT_DOMAIN,CLIENT,OIDC)
    if MODE=='catalog' and user!='id-bidsmith-api': raise RuntimeError('Catalog requires the read-only API identity')
    engine=create_engine(URL.create('postgresql+psycopg',username=user,host=host,database=os.getenv('PGDATABASE','bidsmith'),query={'sslmode':'verify-full','sslrootcert':'/etc/ssl/certs/ca-certificates.crt'}),pool_pre_ping=True,pool_recycle=1800)
    @event.listens_for(engine,'do_connect')
    def token(dialect,conn_rec,cargs,cparams): cparams['password']=credential.get_token('https://ossrdbms-aad.database.windows.net/.default').token
elif MODE!='closed': raise RuntimeError('Unknown mode')
meta=MetaData()
records=Table('bs_records',meta,Column('id',String(64),primary_key=True),Column('owner',String(64),nullable=False,index=True),Column('kind',String(32),nullable=False),Column('payload',Text,nullable=False))
sessions=Table('bs_sessions',meta,Column('id',String(64),primary_key=True),Column('owner',String(64),nullable=False),Column('expires',BigInteger,nullable=False),Column('user_id',Uuid(as_uuid=True)),Column('tenant_id',Uuid(as_uuid=True)))
flows=Table('bs_flows',meta,Column('id',String(64),primary_key=True),Column('payload',Text,nullable=False),Column('expires',BigInteger,nullable=False))
audit=Table('bs_audit',meta,Column('id',String(64),primary_key=True),Column('owner',String(64),nullable=False),Column('action',String(64),nullable=False),Column('target',String(64),nullable=False),Column('created',String(40),nullable=False))
if MODE=='local': meta.create_all(engine)
app=FastAPI(title='BidSmith Foundation',docs_url=None,redoc_url=None,openapi_url=None)
def now(): return datetime.now(timezone.utc).isoformat()
def uid(): return secrets.token_hex(16)
def digest(x): return hashlib.sha256(x.encode()).hexdigest()
def fail(code,msg): raise HTTPException(code,msg)
def set_db_context(c,name,value):
    # PostgreSQL transaction-local settings drive production RLS. SQLite is used
    # only by the isolated local test harness and has no set_config() function.
    if c.dialect.name == 'postgresql':
        c.execute(text("SELECT set_config(:setting_name,:setting_value,true)"),
                  {'setting_name':name,'setting_value':str(value)})
@contextmanager
def tx():
    if engine is None or MODE=='catalog': fail(503,'Pilot not enabled')
    with engine.begin() as c: yield c

# --- Stage 08 hardening -------------------------------------------------
# In-memory per-IP rate limiting. Production currently runs a single replica
# (min=max=1), so this is effective today; if the app scales out, move this
# to a shared store (e.g. Redis / Service Bus) or Azure Front Door rules.
_rate_hits={}
def rate_limit(req,bucket,limit,window=60):
    fwd=req.headers.get('x-forwarded-for','').split(',')[0].strip()
    ip=fwd or (req.client.host if req.client else 'unknown')
    key=(bucket,ip); now_ts=time.time()
    hits=[t for t in _rate_hits.get(key,[]) if now_ts-t<window]
    if len(hits)>=limit:
        log.warning('rate limit hit bucket=%s',bucket)
        fail(429,'Too many attempts. Please wait a minute and try again.')
    hits.append(now_ts); _rate_hits[key]=hits
    if len(_rate_hits)>10000: _rate_hits.clear()

# OIDC discovery + JWKS cached with TTL instead of fetched per request.
_oidc_cache={'at':0.0,'config':None,'jwks':None}
OIDC_TTL=3600
def oidc_config():
    if _oidc_cache['config'] and time.time()-_oidc_cache['at']<OIDC_TTL:
        return _oidc_cache['config']
    config=httpx.get(OIDC,timeout=10).raise_for_status().json()
    validate_discovery_document(config,TENANT_ID,TENANT_DOMAIN)
    _oidc_cache.update(at=time.time(),config=config,jwks=None)
    return config
def oidc_signing_key(cfg,token):
    if _oidc_cache['jwks'] is None or time.time()-_oidc_cache['at']>=OIDC_TTL:
        _oidc_cache['jwks']=jwt.PyJWKClient(cfg['jwks_uri'],timeout=10)
    try:
        return _oidc_cache['jwks'].get_signing_key_from_jwt(token).key
    except Exception:
        # Key rotation: refresh once, then let the caller fail closed.
        _oidc_cache['jwks']=jwt.PyJWKClient(cfg['jwks_uri'],timeout=10)
        return _oidc_cache['jwks'].get_signing_key_from_jwt(token).key

def cleanup_expired(c):
    # Opportunistic cleanup. RLS presented-token policies mean the API role
    # can only delete rows it can present, so in production this mainly
    # clears the caller's own expired rows; a scheduled admin job should do
    # the full sweep (Stage 09 item). Never block sign-in on cleanup.
    try:
        c.execute(delete(flows).where(flows.c.expires<=int(time.time())))
        c.execute(delete(sessions).where(sessions.c.expires<=int(time.time())))
    except Exception:
        log.warning('expired flow/session cleanup skipped')

def audit_event(c,owner,action,target): c.execute(insert(audit).values(id=uid(),owner=owner,action=action,target=target,created=now()))
def put(c,owner,kind,data,id=None):
    id=id or uid(); data={**data,'id':id}; c.execute(insert(records).values(id=id,owner=owner,kind=kind,payload=json.dumps(data)));return data
def get(c,owner,kind,id):
    s=c.execute(select(records.c.payload).where(records.c.owner==owner,records.c.kind==kind,records.c.id==id)).scalar_one_or_none()
    if s is None: fail(404,'Not found')
    return json.loads(s)
def save(c,owner,kind,id,data): c.execute(update(records).where(records.c.owner==owner,records.c.kind==kind,records.c.id==id).values(payload=json.dumps(data)))
def list_for(c,owner,kind): return [json.loads(x) for x in c.execute(select(records.c.payload).where(records.c.owner==owner,records.c.kind==kind)).scalars()]
def actor(req,c):
    key=req.cookies.get(COOKIE,''); session_id=digest(key)
    set_db_context(c,'bidsmith.session_id',session_id)
    row=c.execute(select(sessions.c.owner,sessions.c.user_id,sessions.c.tenant_id).where(
        sessions.c.id==session_id,sessions.c.expires>int(time.time())
    )).one_or_none()
    if not row: fail(401,'Sign in required')
    owner,user_id,tenant_id=row
    req.state.user_id=user_id; req.state.tenant_id=tenant_id
    set_db_context(c,'bidsmith.actor',owner)
    set_db_context(c,'bidsmith.user_id',user_id or '')
    set_db_context(c,'bidsmith.tenant',tenant_id or '')
    if MODE=='azure' and (not user_id or not tenant_id):
        fail(403,'Active workspace membership required')
    return owner

def cookie(res,key): res.set_cookie(COOKIE,key,httponly=True,secure=MODE!='local',samesite='lax',max_age=3600,path='/')
def sign_in(c,owner,profile,res,issuer=None,subject=None,organisation=''):
    user_id=None
    tenant_id=None
    if issuer is not None or subject is not None:
        if not issuer or not subject: fail(401,'Incomplete verified identity')
        expected_owner=digest(issuer+'|'+subject)
        if not secrets.compare_digest(owner,expected_owner): fail(401,'Identity mapping mismatch')
        set_db_context(c,'bidsmith.actor',owner)
        c.execute(text("INSERT INTO identity.users(issuer,subject) VALUES (:issuer,:subject) ON CONFLICT (issuer,subject) DO NOTHING"),{'issuer':issuer,'subject':subject})
        identity_id=c.execute(text('SELECT id FROM identity.users WHERE issuer=:issuer AND subject=:subject'),{'issuer':issuer,'subject':subject}).scalar_one_or_none()
        if identity_id is None: fail(500,'Identity mapping unavailable')
        user_id=identity_id
        set_db_context(c,'bidsmith.user_id',user_id)
        membership=c.execute(text(
            "SELECT tenant_id,role FROM identity.memberships "
            "WHERE user_id=:user_id AND active ORDER BY tenant_id LIMIT 1"
        ),{'user_id':user_id}).one_or_none()
        if membership is None:
            tenant_id=uuid.uuid4()
            org_name=(organisation or '').strip()[:150]
            if not org_name:
                org_name=(str(profile.get('name') or 'My')[:100] + "'s workspace")[:150]
            set_db_context(c,'bidsmith.tenant',tenant_id)
            c.execute(text("INSERT INTO identity.organisations(id,name) VALUES (:tenant_id,:name)"),
                      {'tenant_id':tenant_id,'name':org_name})
            c.execute(text(
                "INSERT INTO identity.memberships(tenant_id,user_id,role,active) "
                "VALUES (:tenant_id,:user_id,'owner',true)"
            ),{'tenant_id':tenant_id,'user_id':user_id})
            role='owner'
        else:
            tenant_id=membership[0]
            role=str(membership[1])
            set_db_context(c,'bidsmith.tenant',tenant_id)
            org_name=c.execute(text("SELECT name FROM identity.organisations WHERE id=:tenant_id"),
                               {'tenant_id':tenant_id}).scalar_one_or_none()
            if org_name is None: fail(403,'Workspace is unavailable')
        profile={**profile,'organisation':org_name}
    found=c.execute(select(records.c.id).where(records.c.id==owner,records.c.kind=='profile')).scalar_one_or_none()
    if not found: put(c,owner,'profile',profile,owner)
    key=secrets.token_urlsafe(32)
    c.execute(insert(sessions).values(id=digest(key),owner=owner,expires=int(time.time())+3600,
                                      user_id=user_id,tenant_id=tenant_id))
    cookie(res,key)
    audit_event(c,owner,'login',owner)

@app.middleware('http')
async def protections(req:Request,call_next):
    host=(req.headers.get('x-forwarded-host') or req.headers.get('host') or '').split(',')[0].split(':')[0].strip().lower()
    if req.method in ('GET','HEAD') and host in ('bidsmith.uk','www.bidsmith.uk','www.bidsmith.co.uk'):
        target='https://bidsmith.co.uk'+req.url.path+(('?'+req.url.query) if req.url.query else '')
        return RedirectResponse(target,301)
    if req.url.path.startswith('/v1/') and req.url.path!='/v1/billing/webhook' and req.method in ('POST','PATCH','DELETE','PUT') and req.headers.get('origin')!=ORIGIN:
        return JSONResponse({'detail':'Origin not permitted'},403)
    res=await call_next(req)
    res.headers['X-Content-Type-Options']='nosniff';res.headers['Referrer-Policy']='no-referrer';res.headers['X-Frame-Options']='DENY'
    if req.url.path.startswith('/v1/') or req.url.path.startswith('/health'):res.headers['Cache-Control']='no-store'
    return res
@app.get('/health/live')
def live():return {'status':'alive','mode':MODE,'production_ready':False}
@app.get('/health/ready')
def ready():
    if MODE in ('closed','catalog'):return JSONResponse({'status':MODE,'production_ready':False},503)
    try:
        with tx() as c:c.execute(select(records.c.id).limit(1))
    except Exception:return JSONResponse({'status':'database_unavailable'},503)
    return {'status':'foundation_ready','mode':MODE,'production_ready':False}
@app.get('/v1/opportunities')
def opportunities(q: str = Query('', max_length=200), limit: int = Query(25, ge=1, le=100),
                  offset: int = Query(0, ge=0)):
    if MODE in ('local','closed'):
        return {'sample': True, 'items': json.loads((ROOT/'sample.json').read_text())}
    from backend.opportunities import search
    if MODE=='catalog':
        if offset>10000: fail(422,'Offset exceeds preview limit')
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql('SET TRANSACTION READ ONLY')
                conn.exec_driver_sql("SET LOCAL statement_timeout = '5000ms'")
                return search(conn,q,limit,offset)
        except Exception:
            fail(503,'Notice register unavailable')
    with tx() as conn:
        return search(conn, q, limit, offset)
@app.get('/v1/tenders')
def tenders(updatedFrom: str = Query('', max_length=30), updatedTo: str = Query('', max_length=30),
            limit: int = Query(25, ge=1, le=100), cursor: str = Query('', max_length=500),
            stages: str = Query('', max_length=50)):
    from backend.find_a_tender import FindATenderError, list_releases
    try:
        return list_releases(updatedFrom or None, updatedTo or None, limit, cursor or None,
                             [x for x in stages.split(',') if x] or None)
    except ValueError as e: fail(422, str(e))
    except FindATenderError as e: fail(e.status, str(e))
@app.get('/v1/tenders/record/{ocid}')
def tender_record(ocid: str):
    from backend.find_a_tender import FindATenderError, get_record_package
    try: return get_record_package(ocid)
    except FindATenderError as e: fail(e.status, str(e))
@app.get('/v1/tenders/{notice_id}')
def tender_notice(notice_id: str):
    from backend.find_a_tender import FindATenderError, get_notice
    try: return get_notice(notice_id)
    except FindATenderError as e: fail(e.status, str(e))
@app.get('/v1/auth/login')
def login(req:Request,intent:str='signin',organisation:str=''):
    rate_limit(req,'auth-login',20)
    if intent not in ('signin','signup'): fail(400,'Invalid authentication intent')
    if len(organisation)>150: fail(422,'Organisation name is too long')
    if MODE=='local':
        # Synthetic persona only. Two fixed identities for isolation tests.
        who='b' if req.query_params.get('persona')=='b' else 'a'; owner=digest('synthetic-'+who)
        res=RedirectResponse('/workspace',303)
        with tx() as c:sign_in(c,owner,{'name':'Sandbox '+who.upper(),'email':who+'@example.invalid','organisation':'Synthetic organisation '+who.upper()},res)
        return res
    if MODE!='azure': fail(503,'Entra sign-in is not configured')
    config=oidc_config()
    state=secrets.token_urlsafe(32); nonce=secrets.token_urlsafe(32); verifier=secrets.token_urlsafe(64)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    with tx() as c:
        set_db_context(c,'bidsmith.flow_id',digest(state))
        cleanup_expired(c)
        c.execute(insert(flows).values(id=digest(state),payload=json.dumps({
            'nonce':nonce,'verifier':verifier,'organisation':organisation.strip()
        }),expires=int(time.time())+600))
    url=build_authorization_url(
        config['authorization_endpoint'],CLIENT,ORIGIN+'/v1/auth/callback',
        USER_FLOW,state,nonce,challenge,prompt='create' if intent=='signup' else None
    )
    flow_cookie='bs_flow_'+digest(state)[:16]
    res=RedirectResponse(url,303)
    res.set_cookie(flow_cookie,state,httponly=True,secure=True,samesite='lax',max_age=600,path='/')
    return res
@app.get('/v1/auth/callback')
def callback(req:Request,code:str='',state:str='',error:str='',error_description:str=''):
    rate_limit(req,'auth-callback',30)
    if MODE!='azure': fail(503,'Entra sign-in is not configured')
    if error:
        # Entra returned an error (e.g. user cancelled, consent denied).
        # Log the error code only; never reflect provider text to the user.
        log.warning('auth callback provider error: %s',error[:100])
        return RedirectResponse('/workspace?auth_error=1',303)
    if not code or not state: fail(400,'Authentication response is missing code or state')
    flow_cookie='bs_flow_'+digest(state)[:16]
    if not secrets.compare_digest(state,req.cookies.get(flow_cookie,'')):
        fail(400,'Login state cookie mismatch; restart sign-in')
    with tx() as c:
        set_db_context(c,'bidsmith.flow_id',digest(state))
        raw=c.execute(delete(flows).where(flows.c.id==digest(state),flows.c.expires>int(time.time())).returning(flows.c.payload)).scalar_one_or_none()
    if not raw:fail(400,'Expired login flow; restart sign-in')
    f=json.loads(raw)
    try:
        cfg=oidc_config()
        tokens=httpx.post(cfg['token_endpoint'],data={'grant_type':'authorization_code','client_id':CLIENT,'client_secret':SECRET,'code':code,'redirect_uri':ORIGIN+'/v1/auth/callback','code_verifier':f['verifier']},timeout=15).raise_for_status().json()
        t=tokens['id_token']; key=oidc_signing_key(cfg,t)
        claims=jwt.decode(t,key,algorithms=['RS256'],audience=CLIENT,issuer=cfg['issuer'],options={'require':['exp','iat','sub','iss','aud','nonce']})
        validate_claims(claims,TENANT_ID,CLIENT,f['nonce'],issuer=cfg['issuer'])
    except Exception as exc:
        log.warning('auth callback identity verification failed: %s: %s',type(exc).__name__,str(exc)[:300])
        fail(401,'Identity verification failed')
    owner=digest(claims['iss']+'|'+claims['sub']);res=RedirectResponse('/workspace',303)
    email=claims.get('email') or (claims.get('emails') or [''])[0];name=claims.get('name') or email or 'Member'
    try:
        with tx() as c:
            sign_in(c,owner,{'name':str(name)[:100],'email':str(email)[:254],'organisation':''},
                    res,issuer=claims['iss'],subject=claims['sub'],organisation=f.get('organisation',''))
    except HTTPException:
        raise
    except Exception as exc:
        log.exception('auth callback provisioning failed: %s',type(exc).__name__)
        fail(500,'Workspace provisioning failed')
    log.info('auth callback provisioning ok')
    res.delete_cookie(flow_cookie,path='/')
    return res
@app.post('/v1/auth/logout',status_code=204)
def logout(req:Request):
    with tx() as c:
        session_id=digest(req.cookies.get(COOKIE,''))
        set_db_context(c,'bidsmith.session_id',session_id)
        c.execute(delete(sessions).where(sessions.c.id==session_id))
    res=Response(status_code=204);res.delete_cookie(COOKIE,path='/');return res
class Model(BaseModel):model_config=ConfigDict(extra='forbid')
class Profile(Model):
    name:str|None=Field(None,max_length=100);organisation:str|None=Field(None,max_length=150);job_title:str|None=Field(None,max_length=100);notify_deadlines:bool|None=None;notify_team:bool|None=None;notify_product:bool|None=None
@app.get('/v1/me')
def me(req:Request):
    with tx() as c:
        o=actor(req,c)
        profile=get(c,o,'profile',o)
        if MODE=='azure':
            row=c.execute(text(
                "SELECT m.role,o.name FROM identity.memberships m "
                "JOIN identity.organisations o ON o.id=m.tenant_id "
                "WHERE m.user_id=current_setting('bidsmith.user_id',true)::uuid "
                "AND m.tenant_id=current_setting('bidsmith.tenant',true)::uuid AND m.active"
            )).one_or_none()
            if row is None: fail(403,'Active workspace membership required')
            labels={'owner':'Owner','admin':'Bid Manager','editor':'Writer','reviewer':'Reviewer','viewer':'Viewer'}
            profile['organisation']=row[1]
            profile['role']=labels.get(str(row[0]),'Viewer')
        return profile
@app.patch('/v1/me')
def patch_me(req:Request,data:Profile):
    with tx() as c:o=actor(req,c);p=get(c,o,'profile',o);p.update(data.model_dump(exclude_none=True));save(c,o,'profile',o,p);audit_event(c,o,'profile.update',o);return p
Status=Literal['Considering','Drafting','In review','Submitted','Awarded','Not awarded']
Role=Literal['Owner','Bid Manager','Writer','Reviewer','Viewer']
class Bid(Model):
    title:str=Field(min_length=1,max_length=200);buyer:str=Field('',max_length=200);deadline:str=Field('',max_length=40);status:Status='Considering';lead:str=Field('',max_length=100)
class BidPatch(Model):
    title:str|None=Field(None,min_length=1,max_length=200);buyer:str|None=Field(None,max_length=200);deadline:str|None=Field(None,max_length=40);status:Status|None=None;lead:str|None=Field(None,max_length=100)
class Member(Model):
    name:str=Field(min_length=1,max_length=100);email:str=Field(min_length=3,max_length=254);role:Role='Viewer'
class MemberPatch(Model):
    name:str|None=Field(None,min_length=1,max_length=100);email:str|None=Field(None,min_length=3,max_length=254);role:Role|None=None
# Directory roles are labels only, not membership or delegated permissions.
def validate_fields(d):
    if 'deadline' in d and d['deadline']:
        try:datetime.fromisoformat(d['deadline'].replace('Z','+00:00'))
        except ValueError:fail(422,'Invalid deadline')
    if 'email' in d and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',d['email']):fail(422,'Invalid email')
def resource(path,kind,create_model,patch_model):
    def ls(req:Request):
        with tx() as c:o=actor(req,c);return {'items':list_for(c,o,kind)}
    def create(req:Request,data):
        d=data.model_dump();validate_fields(d)
        with tx() as c:o=actor(req,c);p=put(c,o,kind,{**d,'created':now()});audit_event(c,o,kind+'.create',p['id']);return p
    def patch(req:Request,id:str,data):
        d=data.model_dump(exclude_none=True);validate_fields(d)
        with tx() as c:o=actor(req,c);p=get(c,o,kind,id);p.update(d);save(c,o,kind,id,p);audit_event(c,o,kind+'.update',id);return p
    def remove(req:Request,id:str):
        with tx() as c:o=actor(req,c);get(c,o,kind,id);c.execute(delete(records).where(records.c.owner==o,records.c.kind==kind,records.c.id==id));audit_event(c,o,kind+'.delete',id)
        return Response(status_code=204)
    create.__annotations__['data']=create_model;patch.__annotations__['data']=patch_model
    app.add_api_route(path,ls,methods=['GET']);app.add_api_route(path,create,methods=['POST'],status_code=201);app.add_api_route(path+'/{id}',patch,methods=['PATCH']);app.add_api_route(path+'/{id}',remove,methods=['DELETE'],status_code=204)
resource('/v1/bids','bid',Bid,BidPatch);resource('/v1/team-members','directory',Member,MemberPatch)
class Enquiry(Model):
    name:str=Field(min_length=1,max_length=100);email:str=Field(max_length=254);organisation:str=Field('',max_length=200);role:str=Field('',max_length=100);org_size:str=Field('',max_length=100);bids_per_year:str=Field('',max_length=100);message:str=Field('',max_length=2000)
class Alert(Model):
    name:str=Field(min_length=1,max_length=100);email:str=Field(max_length=254)
# Public forms: rate-limited, origin-checked by middleware, stored owner-scoped
# under a dedicated public-forms owner so RLS self-policies are satisfied.
def form(req,kind,data):
    if MODE not in ('local','azure'):fail(503,'Public forms are not enabled')
    rate_limit(req,'public-form',10)
    d=data.model_dump();validate_fields(d)
    owner='synthetic-public' if MODE=='local' else 'public-forms'
    with tx() as c:
        set_db_context(c,'bidsmith.actor',owner)
        put(c,owner,kind,{**d,'created':now()})
    return {'accepted':True,'sandbox':MODE=='local'}
@app.post('/v1/early-access',status_code=201)
def enquiry(req:Request,data:Enquiry):return form(req,'enquiry',data)
@app.post('/v1/price-alerts',status_code=201)
def alert(req:Request,data:Alert):return form(req,'alert',data)
from backend.document_workflow import install as install_document_workflow
install_document_workflow(app,engine,actor,MODE)
from backend.workspace_review import install as install_workspace_review
install_workspace_review(app,engine,actor,MODE)
from backend.trust_features import install as install_trust_features
def audit_list(c,owner):
    # Migration 004 granted INSERT only on bs_audit; SELECT needs migration
    # 005 (bs_audit_select_self + GRANT SELECT). Until that is applied this
    # read is permission-denied in production. Degrade to an empty trail
    # inside a savepoint instead of failing the whole request: a denied
    # SELECT aborts the PostgreSQL transaction, which also broke
    # /v1/export-all (its audit_event insert ran in the same transaction)
    # and, via Promise.all, blanked every compliance tool in the UI.
    try:
        with c.begin_nested():
            rows=c.execute(select(audit.c.action,audit.c.target,audit.c.created)
                           .where(audit.c.owner==owner)
                           .order_by(audit.c.created).limit(500)).all()
    except Exception:
        log.warning('audit trail read unavailable; apply migration 005_audit_select')
        return []
    return [{'action':a,'target':tg,'created':cr} for a,tg,cr in rows]
install_trust_features(app,{'tx':tx,'actor':actor,'put':put,'save':save,'get':get,'list_for':list_for,
 'audit_event':audit_event,'audit_list':audit_list,'now':now,'fail':fail})
from backend.bid_tools import install as install_bid_tools
install_bid_tools(app,{'tx':tx,'actor':actor,'put':put,'save':save,'get':get,'list_for':list_for,
 'audit_event':audit_event,'now':now,'fail':fail})
from backend.billing import install as install_billing
install_billing(app,{'tx':tx,'actor':actor,'records':records,'put':put,'save':save,'get':get,
 'audit_event':audit_event,'digest':digest,'now':now,'fail':fail,'rate_limit':rate_limit,
 'set_db_context':set_db_context,'origin':ORIGIN,
 'secret_key':lambda:STRIPE_KEY,'webhook_secret':lambda:STRIPE_WEBHOOK})
@app.api_route('/v1/{rest:path}',methods=['GET','POST','PATCH','DELETE','PUT'])
def unknown(rest:str):fail(404,'Not implemented in this foundation')
DIST=Path(os.getenv('WEB_DIST',str(ROOT.parent/'web'/'dist')))
if (DIST/'assets').is_dir():app.mount('/assets',StaticFiles(directory=DIST/'assets'),name='assets')
if (DIST/'static').is_dir():app.mount('/static',StaticFiles(directory=DIST/'static'),name='static')
@app.get('/{path:path}')
def web(path:str):
    p=(DIST/path).resolve()
    if p.is_relative_to(DIST.resolve()) and p.is_file():return FileResponse(p)
    if (DIST/'index.html').is_file():return FileResponse(DIST/'index.html')
    fail(503,'Frontend not built')
