"""Scheduled public FTS ingestion; imports sync from the already-tested image."""
from datetime import datetime, timedelta, timezone
import os, time

UTC = timezone.utc
HISTORY_START = datetime(2025, 2, 24, tzinfo=UTC)
WRAPPER_LOCK = 72202706

def parse(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(UTC)

def cursor(start, limit, edges):
    """Follow only completed contiguous windows; overlapping samples cannot hide a gap."""
    while start < limit:
        candidates = [end for end in edges.get(start, ()) if start < end <= limit]
        if not candidates:
            break
        start = max(candidates)
    return start

def completed_edges(conn):
    edges = {}
    for a,b in conn.execute("""SELECT details->>'from', details->>'until'
        FROM procurement.ingestion_runs WHERE source='find-a-tender' AND status='succeeded'
        AND details ? 'from' AND details ? 'until'"""):
        start,end = parse(a),parse(b)
        if end > start:
            edges.setdefault(start, []).append(end)
    return edges

def run():
    import psycopg
    from azure.identity import ManagedIdentityCredential
    from pipelines.sync import sync, stamp
    anchor = parse(os.environ['RECENT_ANCHOR'])
    cutoff = datetime.now(UTC).replace(minute=0,second=0,microsecond=0) - timedelta(hours=1)
    if not HISTORY_START < anchor <= cutoff:
        raise ValueError('Invalid fixed recent-ingestion anchor')
    started=time.monotonic()
    credential=ManagedIdentityCredential(client_id=os.environ['WORK_CLIENT'])
    with psycopg.connect(host=os.environ['PGHOST'], dbname='bidsmith', user='id-bidsmith-worker',
        password=credential.get_token('https://ossrdbms-aad.database.windows.net/.default').token,
        sslmode='verify-full', sslrootcert='/etc/ssl/certs/ca-certificates.crt',
        connect_timeout=15, autocommit=True) as conn:
        if not conn.execute('SELECT pg_try_advisory_lock(%s)',(WRAPPER_LOCK,)).fetchone()[0]:
            print('FTS_ALREADY_RUNNING; no overlapping ingestion',flush=True);return
        try:
            edges=completed_edges(conn)
            # Keep recent releases current before working on older material.
            recent=cursor(anchor,cutoff,edges)
            if recent < cutoff:
                sync(conn,recent,min(cutoff,recent+timedelta(days=7)),size=50)
            # Finish at most four historical weeks per execution; commit/checkpoint after each.
            for _ in range(4):
                if time.monotonic()-started>1200:
                    break
                historical=cursor(HISTORY_START,anchor,completed_edges(conn))
                if historical>=anchor:
                    break
                sync(conn,historical,min(anchor,historical+timedelta(days=7)),size=50)
            edges=completed_edges(conn)
            history=cursor(HISTORY_START,anchor,edges)
            recent=cursor(anchor,cutoff,edges)
            total=conn.execute('SELECT count(*) FROM procurement.releases').fetchone()[0]
            print(f'FTS_INGESTION_PASS history_through={stamp(history)} recent_through={stamp(recent)} cutoff={stamp(cutoff)} stored_releases={total} backfill_complete={history==anchor} recent_complete={recent==cutoff}',flush=True)
        finally:
            conn.execute('SELECT pg_advisory_unlock(%s)',(WRAPPER_LOCK,))

if __name__=='__main__':
    run()
