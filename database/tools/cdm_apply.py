"""Private-network migration; no customer data; public procurement bounded ingest."""
import os, hashlib, json, pathlib, re
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from azure.identity import ManagedIdentityCredential
from fts import fetch

def connect(user,token,db='bidsmith'):
    return psycopg.connect(host=os.environ['PGHOST'],dbname=db,user=user,password=token,sslmode='verify-full',sslrootcert='/etc/ssl/certs/ca-certificates.crt',connect_timeout=15)

def identity(role,client):
    token=ManagedIdentityCredential(client_id=client).get_token('https://ossrdbms-aad.database.windows.net/.default').token
    return connect(role,token)

def main():
    admin=os.environ['PGADMIN']; token=os.environ.pop('PGADMIN_TOKEN')
    roles=[('id-bidsmith-api',os.environ['API_OID']),('id-bidsmith-worker',os.environ['WORK_OID'])]
    with connect(admin,token,'postgres') as c:
        for name,oid in roles:
            if not c.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(name,)).fetchone():
                c.execute("SELECT * FROM pg_catalog.pgaadauth_create_principal_with_oid(%s,%s,'service',false,false)",(name,oid))
            if c.execute("SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR pg_has_role(rolname,'azure_pg_admin','MEMBER') FROM pg_roles WHERE rolname=%s",(name,)).fetchone() != (False,):
                raise RuntimeError('Unexpected elevated runtime role: '+name)
    migration=pathlib.Path('001_cdm.sql').read_bytes(); digest=hashlib.sha256(migration).hexdigest()
    body=migration.decode(); body=re.sub(r'(?m)^BEGIN;\s*','',body,count=1); body=re.sub(r'(?m)^COMMIT;\s*$','',body,count=1)
    with connect(admin,token) as c:
        c.execute("SELECT pg_advisory_xact_lock(72202704)")
        c.execute('CREATE SCHEMA IF NOT EXISTS bidsmith_meta')
        c.execute('CREATE TABLE IF NOT EXISTS bidsmith_meta.migrations (version text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())')
        row=c.execute("SELECT sha256 FROM bidsmith_meta.migrations WHERE version='001_cdm'").fetchone()
        if row is None:
            c.execute(body,prepare=False)
            c.execute("INSERT INTO bidsmith_meta.migrations(version,sha256) VALUES ('001_cdm',%s)",(digest,))
        elif row[0]!=digest: raise RuntimeError('Migration checksum mismatch; stopped')
        # Only the public procurement schema is exposed at this stage; tenant access remains closed.
        for name,_ in roles:
            ident=sql.Identifier(name)
            c.execute(sql.SQL('GRANT CONNECT ON DATABASE bidsmith TO {}').format(ident))
            c.execute(sql.SQL('GRANT USAGE ON SCHEMA procurement TO {}').format(ident))
            c.execute(sql.SQL('GRANT SELECT ON procurement.releases TO {}').format(ident))
        c.execute('GRANT INSERT ON procurement.releases TO "id-bidsmith-worker"')
        c.execute('GRANT SELECT,INSERT,UPDATE ON procurement.ingestion_runs TO "id-bidsmith-worker"')
        count=c.execute("SELECT count(*) FROM information_schema.schemata WHERE schema_name=ANY(%s)",(['identity','procurement','bidding','documents','evidence','compliance','intelligence','workflow','billing','audit'],)).fetchone()[0]
        assert count==10
        rls=c.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=ANY(%s) AND c.relrowsecurity AND c.relforcerowsecurity",(['identity','bidding','documents','evidence','intelligence','workflow','billing','audit'],)).fetchone()[0]
        assert rls==14,rls
    del token
    print('CDM_MIGRATION_PASS schemas=10 forced_rls_tables=14',flush=True)
    rows=fetch(10)
    if not rows: raise RuntimeError('Public feed returned no releases')
    with identity('id-bidsmith-worker',os.environ['WORK_CLIENT']) as c:
        run=c.execute("INSERT INTO procurement.ingestion_runs(source,status) VALUES ('find-a-tender','running') RETURNING id").fetchone()[0]
        inserted=0
        for row in rows:
            args=[row[k] for k in ('source','ocid','release_id','sha256','published_at','source_url')]+[Jsonb(row['raw'])]
            inserted+=c.execute('INSERT INTO procurement.releases(source,ocid,release_id,sha256,published_at,source_url,raw) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',args).rowcount
        c.execute("UPDATE procurement.ingestion_runs SET status='succeeded',completed_at=now(),row_count=%s,details=%s WHERE id=%s",(len(rows),Jsonb({'bounded_sample':True,'inserted':inserted}),run))
    with identity('id-bidsmith-api',os.environ['API_CLIENT']) as c:
        for row in rows:
            assert c.execute('SELECT 1 FROM procurement.releases WHERE source=%s AND ocid=%s AND release_id=%s AND sha256=%s',tuple(row[k] for k in ('source','ocid','release_id','sha256'))).fetchone()
        assert c.execute("SELECT has_table_privilege(current_user,'procurement.releases','INSERT')").fetchone()==(False,)
        bids_oid=c.execute("SELECT c.oid FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='bidding' AND c.relname='bids' AND c.relkind IN ('r','p')").fetchone()
        assert bids_oid is not None, 'bidding.bids table missing'
        assert c.execute("SELECT has_schema_privilege(current_user,'bidding','USAGE')").fetchone()==(False,)
        assert c.execute("SELECT has_table_privilege(current_user,%s::oid,'SELECT')",(bids_oid[0],)).fetchone()==(False,)
    print(f'FTS_POSTGRES_PASS fetched={len(rows)} inserted={inserted} api_readback=PASS api_insert_denied=PASS tenant_read_denied=PASS',flush=True)
    print('CDM_DATABASE_SMOKE_PASS (bounded dataset; not full production acceptance)',flush=True)
if __name__=='__main__': main()
