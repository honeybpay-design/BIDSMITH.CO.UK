"""Scheduled public FTS ingestion; imports sync from the already-tested image."""
from datetime import datetime, timedelta, timezone
import os, time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.request import Request, build_opener

MIN_INTERVAL = 15
MIN_COOLDOWN = 7200

class RateLimited(Exception):
    def __init__(self, until):
        self.until = until
        super().__init__('FTS HTTP 429; retry not before '+until.isoformat())

def retry_time(header, now):
    until = now + timedelta(seconds=MIN_COOLDOWN)
    if header:
        try:
            requested = now + timedelta(seconds=max(0, int(header)))
        except (ValueError, OverflowError):
            try:
                requested = parsedate_to_datetime(header)
                requested = (requested if requested.tzinfo else requested.replace(tzinfo=UTC)).astimezone(UTC)
            except (ValueError, TypeError, OverflowError):
                requested = until
        until = max(until, requested)
    return until

class PacedLoader:
    def __init__(self):
        self.last = None
    def __call__(self, url):
        import simplejson
        from pipelines.sync import validate_url, NoRedirect
        if self.last is not None:
            time.sleep(max(0, MIN_INTERVAL - (time.monotonic()-self.last)))
        self.last = time.monotonic()
        req = Request(validate_url(url), headers={'Accept':'application/json','User-Agent':'BidSmith-FTS/1.0'})
        try:
            with build_opener(NoRedirect).open(req, timeout=60) as response:
                data = response.read(32_000_001)
        except HTTPError as exc:
            if exc.code == 429:
                raise RateLimited(retry_time(exc.headers.get('Retry-After'),datetime.now(UTC))) from None
            raise
        if len(data)>32_000_000:
            raise ValueError('FTS page exceeds size limit')
        return simplejson.loads(data,use_decimal=True)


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
    from psycopg.types.json import Jsonb
    loader = PacedLoader()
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
            cooldown=conn.execute("""SELECT max((details->>'retry_not_before')::timestamptz)
                FROM procurement.ingestion_runs WHERE source='find-a-tender' AND status='partial'
                AND details->>'event'='rate_limit'""").fetchone()[0]
            initial=parse(os.environ['INITIAL_COOLDOWN'])
            cooldown=max(initial,cooldown) if cooldown else initial
            if cooldown > datetime.now(UTC):
                print(f'FTS_RATE_LIMIT_DEFERRED retry_not_before={stamp(cooldown)}; no requests sent',flush=True)
                return
            edges=completed_edges(conn)
            # Keep recent releases current before working on older material.
            recent=cursor(anchor,cutoff,edges)
            for _ in range(7):
                if recent >= cutoff or time.monotonic()-started>1200:
                    break
                end=min(cutoff,recent+timedelta(days=1))
                sync(conn,recent,end,size=100,load=loader)
                recent=cursor(anchor,cutoff,completed_edges(conn))
            if recent<cutoff:
                print(f'FTS_RECENT_CATCHUP_PENDING through={stamp(recent)} cutoff={stamp(cutoff)}',flush=True)
                return
            # Finish at most three historical days per execution; checkpoint each.
            for _ in range(3):
                if time.monotonic()-started>1200:
                    break
                historical=cursor(HISTORY_START,anchor,completed_edges(conn))
                if historical>=anchor:
                    break
                sync(conn,historical,min(anchor,historical+timedelta(days=1)),size=100,load=loader)
            edges=completed_edges(conn)
            history=cursor(HISTORY_START,anchor,edges)
            recent=cursor(anchor,cutoff,edges)
            total=conn.execute('SELECT count(*) FROM procurement.releases').fetchone()[0]
            print(f'FTS_INGESTION_PASS history_through={stamp(history)} recent_through={stamp(recent)} cutoff={stamp(cutoff)} stored_releases={total} backfill_complete={history==anchor} recent_complete={recent==cutoff}',flush=True)
        except RateLimited as exc:
            conn.execute("""INSERT INTO procurement.ingestion_runs(source,status,completed_at,row_count,details)
                VALUES ('find-a-tender','partial',now(),0,%s)""",(Jsonb({'event':'rate_limit','retry_not_before':stamp(exc.until)}),))
            print(f'FTS_RATE_LIMIT_DEFERRED retry_not_before={stamp(exc.until)}; incomplete window retained for replay',flush=True)
        finally:
            conn.execute('SELECT pg_advisory_unlock(%s)',(WRAPPER_LOCK,))

if __name__=='__main__':
    run()
