"""Read-only coverage from successful FTS update-window checkpoints; no API calls."""
from datetime import datetime, timedelta, timezone
UTC=timezone.utc
START=datetime(2025,2,24,tzinfo=UTC)

def instant(x):
    if not isinstance(x,str):raise ValueError('not an ISO datetime')
    v=datetime.fromisoformat(x.replace('Z','+00:00'))
    if v.tzinfo is None:raise ValueError('missing timezone')
    return v.astimezone(UTC)

def coverage(windows,start,end):
    spans=[]
    for a,b in windows:
        try: a,b=instant(a),instant(b)
        except (ValueError,TypeError):continue
        if b>a and b>start and a<end:spans.append((max(a,start),min(b,end)))
    merged=[]
    for a,b in sorted(spans):
        if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    gaps=[];cursor=start
    for a,b in merged:
        if a>cursor:gaps.append((cursor,a))
        cursor=max(cursor,b)
    if cursor<end:gaps.append((cursor,end))
    return {'start':start.isoformat(),'cutoff':end.isoformat(),'complete':not gaps,'covered_hours':round(sum((b-a).total_seconds() for a,b in merged)/3600,2),'missing_hours':round(sum((b-a).total_seconds() for a,b in gaps)/3600,2),'gaps':[[a.isoformat(),b.isoformat()] for a,b in gaps]}

def inspect(conn,now=None):
    from sqlalchemy import text
    now=now or datetime.now(UTC)
    end=now.replace(minute=0,second=0,microsecond=0)-timedelta(hours=1)
    rows=conn.execute(text("""SELECT details->>'from',details->>'until' FROM procurement.ingestion_runs
      WHERE source='find-a-tender' AND status='succeeded' AND details ? 'from' AND details ? 'until'
      AND details ? 'pages'""")).all()
    result=coverage(rows,START,end)
    result['recent_7d']=coverage(rows,max(START,end-timedelta(days=7)),end)
    result['stored_releases_in_scope']=conn.execute(text('SELECT count(*) FROM procurement.releases WHERE source=\'find-a-tender\' AND published_at>=:s'),{'s':START}).scalar_one()
    last=conn.execute(text("SELECT max(completed_at) FROM procurement.ingestion_runs WHERE source='find-a-tender' AND status='succeeded' AND details ? 'pages'" )).scalar_one()
    result['last_successful_window_at']=last.isoformat() if last else None
    return result
