import os, tempfile, pathlib
os.environ['BIDSMITH_MODE']='local'; os.environ['PUBLIC_ORIGIN']='http://127.0.0.1:8000';os.environ['LOCAL_DB']=str(pathlib.Path(tempfile.mkdtemp())/'test.sqlite')
from backend.app import app
from fastapi.testclient import TestClient
ORIGIN={'Origin':'http://127.0.0.1:8000'}
def client():return TestClient(app,base_url=ORIGIN['Origin'],headers=ORIGIN)
def login(who='a'):
    c=client();assert c.get('/v1/auth/login?persona='+who,follow_redirects=False).status_code==303;return c

def test_health():assert client().get('/health/ready').json()['production_ready'] is False
def test_sample():assert client().get('/v1/opportunities').json()['sample'] is True
def test_unauthenticated():assert client().get('/v1/bids').status_code==401
def test_login():assert login().get('/v1/me').json()['email']=='a@example.invalid'
def test_crud_isolation():
    a,b=login(),login('b');r=a.post('/v1/bids',json={'title':'Synthetic tender'});assert r.status_code==201;bid=r.json()['id'];assert bid in [x['id'] for x in a.get('/v1/bids').json()['items']];assert bid not in [x['id'] for x in b.get('/v1/bids').json()['items']];assert b.patch('/v1/bids/'+bid,json={'title':'Not allowed'}).status_code==404;assert b.delete('/v1/bids/'+bid).status_code==404;assert a.patch('/v1/bids/'+bid,json={'status':'Drafting'}).json()['status']=='Drafting';assert a.delete('/v1/bids/'+bid).status_code==204

def test_owner_spoof():assert login().post('/v1/bids',json={'title':'test','owner':'b'}).status_code==422
def test_status_validation():assert login().post('/v1/bids',json={'title':'test','status':'Approved'}).status_code==422
def test_csrf():assert login().post('/v1/bids',json={'title':'test'},headers={'Origin':'https://evil.invalid'}).status_code==403
def test_profile():assert login().patch('/v1/me',json={'job_title':'Bid manager'}).json()['job_title']=='Bid manager'
def test_profile_no_role_escalation():assert login().patch('/v1/me',json={'role':'Admin'}).status_code==422
def test_directory():
    a,b=login(),login('b');r=a.post('/v1/team-members',json={'name':'Reviewer','email':'review@example.invalid','role':'Reviewer'});assert r.status_code==201;id=r.json()['id'];assert b.patch('/v1/team-members/'+id,json={'role':'Owner'}).status_code==404;assert a.patch('/v1/team-members/'+id,json={'role':'Writer'}).status_code==200;assert a.delete('/v1/team-members/'+id).status_code==204

def test_logout():
    c=login();assert c.post('/v1/auth/logout').status_code==204;assert c.get('/v1/me').status_code==401

def test_unknown_route():assert client().get('/v1/documents').status_code==404
def test_form():assert client().post('/v1/price-alerts',json={'name':'Synthetic','email':'test@example.invalid'}).json()['sandbox'] is True
def test_invalid_deadline():assert login().post('/v1/bids',json={'title':'test','deadline':'bad'}).status_code==422
