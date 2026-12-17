import hashlib, hmac, json, os, pathlib, tempfile, time
os.environ.setdefault('BIDSMITH_MODE','local'); os.environ.setdefault('PUBLIC_ORIGIN','http://127.0.0.1:8000')
os.environ.setdefault('LOCAL_DB',str(pathlib.Path(tempfile.mkdtemp())/'test.sqlite'))
from backend.billing import verify_webhook_signature, price_allowlist, subscription_update, PLANS
from backend.app import app
import backend.app as appmod
from fastapi.testclient import TestClient
ORIGIN={'Origin':'http://127.0.0.1:8000'}
OWNER='a'*64

def sign(payload, secret='whsec_test', ts=None):
    ts=ts or int(time.time())
    sig=hmac.new(secret.encode(), str(ts).encode()+b'.'+payload, hashlib.sha256).hexdigest()
    return f't={ts},v1={sig}'

def test_signature_valid_and_invalid():
    payload=b'{"id":"evt_1"}'
    assert verify_webhook_signature(payload, sign(payload), 'whsec_test')
    assert not verify_webhook_signature(payload, sign(payload,'wrong'), 'whsec_test')
    assert not verify_webhook_signature(payload+b'x', sign(payload), 'whsec_test')
    assert not verify_webhook_signature(payload, sign(payload,ts=int(time.time())-1000), 'whsec_test')
    assert not verify_webhook_signature(payload, '', 'whsec_test')

def test_allowlist_defaults_to_owner_prices():
    allow=price_allowlist()
    assert 'price_1TYTN7Eh7wWCG5NnLTsbDqkc' in allow and len(allow)==7
    assert 'price_evil' not in allow

def test_subscription_event_mapping():
    event={'type':'customer.subscription.updated','data':{'object':{
        'id':'sub_1','customer':'cus_1','status':'active','cancel_at_period_end':False,
        'metadata':{'owner':OWNER,'tenant_id':'t-1'},
        'items':{'data':[{'current_period_end':1798761600,'price':{'id':'price_1TYTN7Eh7wWCG5NnLTsbDqkc'}}]}}}}
    owner,fields=subscription_update(event)
    assert owner==OWNER and fields['plan_name']=='Bidsmith Studio' and fields['status']=='active'
    assert subscription_update({'type':'ping','data':{'object':{}}})==(None,{})

def client(): return TestClient(app,base_url=ORIGIN['Origin'],headers=ORIGIN)
def login(who='a'):
    c=client(); assert c.get('/v1/auth/login?persona='+who,follow_redirects=False).status_code==303; return c

def test_billing_endpoints_unconfigured_and_allowlist():
    c=login()
    r=c.get('/v1/billing/subscription'); assert r.status_code==200
    assert r.json()['subscription']['plan_name']=='Practice' and len(r.json()['plans'])==4
    assert c.post('/v1/billing/checkout',json={'price_id':'price_evil'}).status_code==422
    # No Stripe secret in local mode: clean 503, app still works.
    assert c.post('/v1/billing/checkout',json={'price_id':'price_1TYTN7Eh7wWCG5NnLTsbDqkc'}).status_code==503
    assert c.post('/v1/billing/portal',json={}).status_code==409
    assert client().get('/v1/billing/subscription').status_code==401

def test_webhook_dedupe_and_state(monkeypatch):
    monkeypatch.setattr(appmod,'STRIPE_WEBHOOK','whsec_test')
    # Owner hash for synthetic persona a: digest('synthetic-a')
    owner=hashlib.sha256(b'synthetic-a').hexdigest()
    event={'id':'evt_test_1','type':'checkout.session.completed','data':{'object':{
        'customer':'cus_9','subscription':'sub_9','payment_status':'paid',
        'metadata':{'owner':owner,'tenant_id':'','price_id':'price_1TYTNCEh7wWCG5NnDcoX3gFZ'}}}}
    payload=json.dumps(event).encode()
    c=TestClient(app,base_url=ORIGIN['Origin'])  # no Origin header: webhook exempt from CSRF
    r=c.post('/v1/billing/webhook',content=payload,headers={'Stripe-Signature':sign(payload),'Content-Type':'application/json'})
    assert r.status_code==200 and r.json()=={'received':True}
    r2=c.post('/v1/billing/webhook',content=payload,headers={'Stripe-Signature':sign(payload),'Content-Type':'application/json'})
    assert r2.json().get('duplicate') is True
    bad=c.post('/v1/billing/webhook',content=payload,headers={'Stripe-Signature':'t=1,v1=bad','Content-Type':'application/json'})
    assert bad.status_code==400
    sub=login().get('/v1/billing/subscription').json()
    assert sub['subscription']['plan_name']=='Bidsmith Practice' and sub['has_customer'] is True
