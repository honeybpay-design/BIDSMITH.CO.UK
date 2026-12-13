import os,sys,uuid,json,hashlib
from datetime import datetime,timezone
import httpx
from azure.identity import ManagedIdentityCredential
sys.path.insert(0,'/app/stage05')
from document_pipeline import fixture
c=ManagedIdentityCredential(client_id=os.environ['WORK_CLIENT']); h={'Authorization':'Bearer '+c.get_token('https://storage.azure.com/.default').token,'x-ms-version':'2023-11-03','x-ms-blob-type':'BlockBlob','If-None-Match':'*'}
base='https://stbidsmith93e18288.blob.core.windows.net/quarantine/stage05/audit-'+os.environ['AUDIT_ID']+'/'
# Standard harmless EICAR antivirus test marker, not actual malware. Never process it.
eicar=b'X5O!P%@AP[4'+bytes([92])+b'PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*'
for name,data,ct in [('clean.pdf',fixture(['Synthetic audit fixture only.']),'application/pdf'),('eicar.txt',eicar,'text/plain')]:
    r=httpx.put(base+name,headers={**h,'Content-Type':ct},content=data,timeout=60,follow_redirects=False);r.raise_for_status()
    print('SCAN_AUDIT_FIXTURE '+json.dumps({'uri':base+name,'etag':r.headers['etag'],'sha256':hashlib.sha256(data).hexdigest(),'expected':'CLEAN' if name=='clean.pdf' else 'BLOCKED'}),flush=True)
