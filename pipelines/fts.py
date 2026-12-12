"""Bounded public OCDS feed sample; never writes customer data or git files."""
import argparse, hashlib, json, urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode, urlsplit
BASE='https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages'

def normalize(package, source_url=BASE, *, dumps=json.dumps):
    if not isinstance(package.get('releases'), list):
        raise ValueError('Missing OCDS releases array')
    rows=[]
    for release in package['releases']:
        if not all(isinstance(release.get(k),str) and release[k] for k in ('ocid','id','date')):
            raise ValueError('Missing OCDS identity/date')
        date=datetime.fromisoformat(release['date'].replace('Z','+00:00'))
        if date.tzinfo is None: raise ValueError('Missing date timezone')
        raw=dumps(release,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        rows.append(dict(source='find-a-tender',ocid=release['ocid'],release_id=release['id'],published_at=release['date'],sha256=hashlib.sha256(raw.encode()).hexdigest(),source_url=source_url,raw=release))
    return rows

def fetch(limit):
    url=BASE+'?'+urlencode({'limit':limit})
    req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'BidSmith-data-validation/1.0'})
    with urllib.request.urlopen(req,timeout=45) as response:
        if urlsplit(response.geturl()).hostname!='www.find-tender.service.gov.uk': raise ValueError('Unexpected redirect')
        data=response.read(20_000_001)
    if len(data)>20_000_000: raise ValueError('Response too large')
    return normalize(json.loads(data),url)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int,default=10,choices=range(1,101));p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    rows=fetch(a.limit)
    if not rows: raise SystemExit('No releases returned; not a pass')
    a.output.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    print(f'FTS_SAMPLE_PASS: {len(rows)} real releases; bounded sample only; not a complete feed')
