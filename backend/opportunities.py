"""Public release search against the CDM. Retain the source identity and publication date."""
from sqlalchemy import text

SEARCH = text("""
WITH latest AS (
    SELECT DISTINCT ON (ocid, release_id) ocid, release_id, published_at, raw, source_url
    FROM procurement.releases WHERE source='find-a-tender'
    ORDER BY ocid, release_id, ingested_at DESC, sha256 DESC
)
SELECT ocid, release_id, published_at, source_url, raw->'tender'->>'title' AS title,
    raw->'buyer'->>'name' AS buyer, raw->'tender'->>'description' AS description,
    raw->'tender'->'tenderPeriod'->>'endDate' AS deadline,
    raw->'tender'->>'mainProcurementCategory' AS category
FROM latest WHERE raw->'tender'->>'title' IS NOT NULL AND
    (strpos(lower(concat_ws(' ',ocid,release_id,raw->'tender'->>'title',raw->'buyer'->>'name')),lower(:q)) > 0 OR :q='')
ORDER BY published_at DESC, ocid, release_id LIMIT :count OFFSET :offset
""")


def search(conn, query, limit, offset):
    rows = conn.execute(SEARCH, {'q': query.strip(), 'count': limit + 1, 'offset': offset}).mappings().all()
    return {'sample': False, 'items': [dict(row) for row in rows[:limit]],
            'has_more': len(rows) > limit}
