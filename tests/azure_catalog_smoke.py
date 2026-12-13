"""Run only in an authorised Azure private-network Job; uses public FTS records."""
import os
from datetime import datetime
import psycopg
from azure.identity import ManagedIdentityCredential
from pipelines.sync import sync
from fastapi.testclient import TestClient

def connection(user,client):
    return psycopg.connect(host=os.environ['PGHOST'],dbname='bidsmith',user=user,
        password=ManagedIdentityCredential(client_id=client).get_token('https://ossrdbms-aad.database.windows.net/.default').token,
        sslmode='verify-full',sslrootcert='/etc/ssl/certs/ca-certificates.crt',connect_timeout=15,autocommit=True)
start=datetime.fromisoformat('2025-01-06T00:00:00+00:00');end=datetime.fromisoformat('2025-01-07T00:00:00+00:00')
with connection('id-bidsmith-worker',os.environ['WORK_CLIENT']) as c:
    sync(c,start,end,size=20)
    q="""SELECT id,row_count FROM procurement.ingestion_runs WHERE source='find-a-tender' AND status='succeeded' AND details->>'from'='2025-01-06T00:00:00Z' AND details->>'until'='2025-01-07T00:00:00Z' ORDER BY completed_at DESC LIMIT 1"""
    first=c.execute(q).fetchone(); assert first and first[1]>0, 'No historical release data'
    sync(c,start,end,size=20)
    assert c.execute(q).fetchone()==first, 'Checkpoint was not reused'
    print('FTS_SYNC_AZURE_PASS row_count=',first[1],flush=True)
with connection('id-bidsmith-api',os.environ['AZURE_CLIENT_ID']) as c:
    total=c.execute('SELECT count(*) FROM procurement.releases').fetchone()[0]
    assert total>0
    assert c.execute("SELECT has_table_privilege(current_user,'procurement.releases','INSERT')").fetchone()==(False,)
    assert c.execute("SELECT has_schema_privilege(current_user,'bidding','USAGE')").fetchone()==(False,)
    print('FTS_API_IDENTITY_PASS total_releases=',total,flush=True)
from backend.app import app
with TestClient(app) as t:
    r=t.get('/v1/opportunities',params={'limit':1});r.raise_for_status(); p=r.json()
    assert p['sample'] is False and len(p['items'])==1
    ocid=p['items'][0]['ocid']; assert p['items'][0]['source_url'].startswith('https://www.find-tender.service.gov.uk/')
    s=t.get('/v1/opportunities',params={'q':ocid});s.raise_for_status();assert any(x['ocid']==ocid for x in s.json()['items'])
    assert t.get('/v1/opportunities?limit=101').status_code==422
    assert t.get('/v1/auth/login',follow_redirects=False).status_code==503
    assert t.get('/v1/me').status_code==503 and t.get('/v1/bids').status_code==503
    assert t.post('/v1/early-access',headers={'Origin':os.environ['PUBLIC_ORIGIN']},json={'name':'Synthetic','email':'test@example.invalid'}).status_code==503
    assert t.get('/health/ready').status_code==503
    assert t.get('/preview').status_code==200
print('STAGE04_AZURE_CATALOG_SMOKE_PASS',flush=True)
