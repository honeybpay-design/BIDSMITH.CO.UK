"""Durable synthetic review workspace; no real customer upload, AI call or export."""
import json, os, re, uuid
from typing import Literal
from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from backend import ai_orchestration as ai, document_workflow as w

def checked(snapshot):
    if not isinstance(snapshot,dict) or snapshot.get('synthetic') is not True: raise ValueError('Synthetic only')
    s=ai.snapshot(snapshot['tenant_id'],snapshot['draft'],snapshot['evidence'],snapshot['ai_review'])
    if s!=snapshot: raise ValueError('Snapshot integrity failure')
    return s

def lock(c,t,k):
    w.execute(c,'SELECT pg_advisory_xact_lock(hashtextextended(:k,0))',k='review:'+t+':'+k)

def publish(engine,t,k,author,label,snapshot):
    """Trusted worker only. Serialize with reviewer, never mutate an old snapshot."""
    t,k,author=map(ai.uid,(t,k,author));s=checked(snapshot)
    if s['tenant_id']!=t or label not in ('stage06-evidence','deterministic-fixture'):raise ValueError('Scope mismatch')
    with engine.begin() as c:
        w.scope(c,t);lock(c,t,k)
        row=w.execute(c,'SELECT author_id,label,current_version FROM workflow.review_cases WHERE tenant_id=:t AND id=:k',t=t,k=k).mappings().one_or_none()
        if row:
            if str(row['author_id'])!=author or row['label']!=label:raise ValueError('Case identity mismatch')
            v=row['current_version'];old=w.execute(c,'SELECT snapshot_sha256 FROM workflow.review_snapshots WHERE tenant_id=:t AND case_id=:k AND version=:v',t=t,k=k,v=v).scalar_one()
            if old==s['snapshot_sha256']:return v
            v+=1
            w.execute(c,'UPDATE workflow.review_cases SET current_version=:v WHERE tenant_id=:t AND id=:k',t=t,k=k,v=v)
        else:
            v=1;w.execute(c,'INSERT INTO workflow.review_cases(tenant_id,id,author_id,current_version,label,synthetic) VALUES (:t,:k,:a,:v,:l,true)',t=t,k=k,a=author,v=v,l=label)
        w.execute(c,'INSERT INTO workflow.review_snapshots(tenant_id,case_id,version,snapshot_sha256,gate,snapshot) VALUES (:t,:k,:v,:h,:g,CAST(:s AS jsonb))',t=t,k=k,v=v,h=s['snapshot_sha256'],g=s['gate'],s=json.dumps(s))
        w.audit(c,t,None,'review.synthetic.published',k,{'version':v,'snapshot_sha256':s['snapshot_sha256'],'label':label})
    return v

def member(c,t,actor):
    user=w.membership(c,t,actor)
    role=w.execute(c,'SELECT role FROM identity.memberships WHERE tenant_id=:t AND user_id=:u AND active',t=t,u=user).scalar_one()
    return user,role

def list_memberships(engine,actor):
    if not isinstance(actor,str) or not re.fullmatch('[a-f0-9]{64}',actor):raise HTTPException(401,'Sign in required')
    with engine.begin() as c:
        w.execute(c,"SELECT set_config('bidsmith.tenant','',true),set_config('bidsmith.actor',:a,true)",a=actor)
        rows=w.execute(c,'SELECT tenant_id,role FROM identity.memberships WHERE active ORDER BY tenant_id LIMIT 100').mappings().all()
        return [{'tenant_id':str(r['tenant_id']),'role':r['role']} for r in rows]

SELECT='''SELECT c.id,c.author_id,c.label,c.current_version AS version,s.snapshot,s.snapshot_sha256,s.gate,d.decision,d.created_at AS decided_at FROM workflow.review_cases c JOIN workflow.review_snapshots s ON (s.tenant_id,s.case_id,s.version)=(c.tenant_id,c.id,c.current_version) LEFT JOIN workflow.review_decisions d ON (d.tenant_id,d.case_id,d.version)=(s.tenant_id,s.case_id,s.version) WHERE c.tenant_id=:t'''
def representation(row,user,role):
    s=checked(row['snapshot'])
    if s['snapshot_sha256']!=row['snapshot_sha256'] or s['gate']!=row['gate']:raise ValueError('Stored snapshot mismatch')
    return {'id':str(row['id']),'version':row['version'],'label':row['label'],'snapshot':s,'decision':row['decision'],'decided_at':row['decided_at'],'can_review':role=='reviewer' and user!=str(row['author_id']) and row['decision'] is None,'production_export_allowed':False}

def list_cases(engine,t,actor):
    t=ai.uid(t)
    with engine.begin() as c:
        user,role=member(c,t,actor)
        return [representation(r,user,role) for r in w.execute(c,SELECT+' ORDER BY c.created_at DESC,c.id LIMIT 100',t=t).mappings()]

class Decision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1,le=2147483647,strict=True)
    snapshot_sha256:str=Field(pattern='^[a-f0-9]{64}$')
    decision:Literal['approve','reject']

def validate_decision(row,user,role,data):
    if role!='reviewer' or user==str(row['author_id']):raise HTTPException(403,'Independent reviewer required')
    if row['version']!=data.version or row['snapshot_sha256']!=data.snapshot_sha256:raise HTTPException(409,'Snapshot changed; refresh')
    s=checked(row['snapshot'])
    if s['snapshot_sha256']!=data.snapshot_sha256 or s['gate']!=row['gate']:raise HTTPException(409,'Snapshot integrity failure')
    if row['decision'] is not None:raise HTTPException(409,'Version already decided')
    if data.decision=='approve' and s['gate']!='HUMAN_REVIEW_REQUIRED':raise HTTPException(409,'Mandatory evidence gate blocked')

def decide(engine,t,k,actor,data):
    t,k=map(ai.uid,(t,k))
    with engine.begin() as c:
        user,role=member(c,t,actor);lock(c,t,k)
        row=w.execute(c,SELECT+' AND c.id=:k',t=t,k=k).mappings().one_or_none()
        if row is None:raise HTTPException(404,'Not found')
        validate_decision(row,user,role,data)
        w.execute(c,'INSERT INTO workflow.review_decisions(tenant_id,case_id,version,snapshot_sha256,reviewer_id,decision) VALUES (:t,:k,:v,:h,:u,:d)',t=t,k=k,v=data.version,h=data.snapshot_sha256,u=user,d=data.decision)
        w.audit(c,t,user,'review.synthetic.'+data.decision,k,{'version':data.version,'snapshot_sha256':data.snapshot_sha256})
        return {'id':k,'version':data.version,'decision':data.decision,'production_export_allowed':False}

def routes(app,engine,resolve):
    # resolve is the server-side verified session resolver; no identity in body/header.
    @app.get('/v1/review-workspace/memberships')
    def memberships(request:Request):return {'items':list_memberships(engine,resolve(request)),'synthetic':True}
    @app.get('/v1/tenants/{tenant}/review-cases')
    def cases(tenant:uuid.UUID,request:Request):return {'items':list_cases(engine,str(tenant),resolve(request)),'synthetic':True}
    @app.post('/v1/tenants/{tenant}/review-cases/{case}/decision')
    def decision(tenant:uuid.UUID,case:uuid.UUID,data:Decision,request:Request):return decide(engine,str(tenant),str(case),resolve(request),data)

def install(app,engine,actor,mode):
    if mode!='azure' or os.getenv('BIDSMITH_SYNTHETIC_REVIEW_API')!='YES':return
    def resolve(req):
        with engine.begin() as c:return actor(req,c)
    routes(app,engine,resolve)
