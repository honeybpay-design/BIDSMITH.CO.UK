"""Synchronise FTS update windows. Run with python -m pipelines.sync."""
import argparse
import simplejson as json
import os
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import psycopg
from psycopg.types.json import Jsonb
from pipelines.fts import BASE, normalize


def validate_url(url):
    parts = urlsplit(url)
    if (parts.scheme, parts.netloc, parts.path) != ('https', 'www.find-tender.service.gov.uk', urlsplit(BASE).path):
        raise ValueError('Unrecognised FTS page URL')
    return url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_page(url):
    request = Request(validate_url(url), headers={'Accept': 'application/json', 'User-Agent': 'BidSmith-FTS/1.0'})
    for attempt in range(4):
        try:
            with build_opener(NoRedirect).open(request, timeout=60) as response:
                data = response.read(32_000_001)
            if len(data) > 32_000_000:
                raise ValueError('FTS page exceeds size limit')
            return json.loads(data, use_decimal=True)
        except (HTTPError, URLError, TimeoutError) as exc:
            if attempt == 3 or isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(2 ** attempt)


def stamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def sync(conn, start, end, size=50, load=read_page):
    """Atomic weekly checkpoints. Replaying a failed window preserves earlier pages."""
    if start.tzinfo is None or end.tzinfo is None or start >= end or not 1 <= size <= 100:
        raise ValueError('Expected ordered timezone-aware dates and a page size from 1 to 100')
    if not conn.autocommit:
        raise ValueError('Worker requires an autocommit connection for independent page transactions')
    if not conn.execute('SELECT pg_try_advisory_lock(72202705)').fetchone()[0]:
        raise RuntimeError('Another FTS sync is active')
    try:
        # Resume only a contiguous chain beginning at the requested historical boundary.
        while start < end:
            checkpoint = conn.execute("""
                SELECT max((details->>'until')::timestamptz) FROM procurement.ingestion_runs
                WHERE source='find-a-tender' AND status='succeeded'
                AND details->>'from'=%s AND (details->>'until')::timestamptz <= %s
            """, (stamp(start), end)).fetchone()[0]
            if checkpoint and checkpoint > start:
                start = checkpoint
                continue
            until = min(end, start + timedelta(days=7))
            details = {'from': stamp(start), 'until': stamp(until)}
            run = conn.execute("""INSERT INTO procurement.ingestion_runs(source,status,details)
                VALUES ('find-a-tender','running',%s) RETURNING id""", (Jsonb(details),)).fetchone()[0]
            url = BASE + '?' + urlencode({'updatedFrom': stamp(start), 'updatedTo': stamp(until), 'limit': size})
            seen = set()
            count = inserted = 0
            try:
                while url:
                    validate_url(url)
                    if url in seen:
                        raise ValueError('Repeated FTS pagination cursor')
                    seen.add(url)
                    package = load(url)
                    rows = normalize(package, url, dumps=json.dumps)
                    with conn.transaction():
                        for row in rows:
                            inserted += conn.execute("""INSERT INTO procurement.releases
                                (source,ocid,release_id,sha256,published_at,source_url,raw)
                                VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                                (row['source'], row['ocid'], row['release_id'], row['sha256'],
                                 row['published_at'], url, Jsonb(row['raw'], dumps=json.dumps))).rowcount
                    count += len(rows)
                    url = package.get('links', {}).get('next')
                details.update(pages=len(seen), inserted=inserted)
                conn.execute("""UPDATE procurement.ingestion_runs SET status='succeeded',
                    row_count=%s,completed_at=now(),details=%s WHERE id=%s""", (count, Jsonb(details), run))
            except Exception:
                conn.execute("""UPDATE procurement.ingestion_runs SET status='failed',
                    completed_at=now(),row_count=%s WHERE id=%s""", (count, run))
                raise
            start = until
    finally:
        conn.execute('SELECT pg_advisory_unlock(72202705)')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--from', dest='start', required=True, type=datetime.fromisoformat)
    parser.add_argument('--until', dest='end', type=datetime.fromisoformat)
    args = parser.parse_args()
    from azure.identity import ManagedIdentityCredential
    credential = ManagedIdentityCredential(client_id=os.environ['WORK_CLIENT'])
    with psycopg.connect(host=os.environ['PGHOST'], dbname=os.getenv('PGDATABASE', 'bidsmith'),
                         user='id-bidsmith-worker', sslmode='verify-full',
                         sslrootcert='/etc/ssl/certs/ca-certificates.crt',
                         password=credential.get_token('https://ossrdbms-aad.database.windows.net/.default').token,
                         autocommit=True) as conn:
        sync(conn, args.start, args.end or datetime.now(timezone.utc).replace(microsecond=0))
