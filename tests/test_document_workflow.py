import datetime as dt, json, os, sys, unittest, uuid
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
import httpx
from backend import document_workflow as w
from pipelines.fts_coverage import coverage,START,UTC

T=str(uuid.uuid4());F=str(uuid.uuid4()); URI=w.BLOB+w.path(T,F)
CLEAN={'Uri':URI,'Etag':'0xABC123','Verdict':'No Threat Found','CorrelationId':'abc','Finished':'2026-12-13T02:00:00Z'}
class Credential:
    def get_token(self,scope):return SimpleNamespace(token='mock-token')
class TestWorkflow(unittest.TestCase):
    def test_exact_scan_attestation(self):
        self.assertEqual(w.verdict(URI,'"0xABC123"',[CLEAN])[0],'CLEAN')
        self.assertEqual(w.verdict(URI,'0xABC123',[])[0],'PENDING')
        self.assertEqual(w.verdict(URI,'0xABC123',[dict(CLEAN,Etag='0xOTHER')])[0],'PENDING')
        self.assertEqual(w.verdict(URI,'0xABC123',[dict(CLEAN,Uri=URI+'x')])[0],'PENDING')
        for r in [dict(CLEAN,Verdict='Malicious'),dict(CLEAN,Verdict='Error'),dict(CLEAN,CorrelationId=''),dict(CLEAN,Finished='bad'),dict(CLEAN,Finished='2026-12-13T02:00:00')]:
            self.assertEqual(w.verdict(URI,'0xABC123',[CLEAN,r])[0],'BLOCKED')
    def test_fixture_only(self):
        self.assertEqual(w.fixture(),w.fixture());self.assertTrue(w.fixture().startswith(b'%PDF-'))
        with self.assertRaises(HTTPException):w.accept(None,None,T,'a'*64,F,b'%PDF-other')
    def test_blob_no_overwrite_and_etag(self):
        seen=[]
        def handler(req):
            seen.append(req)
            if req.method=='PUT':return httpx.Response(201,headers={'etag':'"0xABC123"'})
            return httpx.Response(200,headers={'etag':'"0xABC123"'},content=w.fixture())
        a=w.Azure('x',http=httpx.Client(transport=httpx.MockTransport(handler)),credential=Credential())
        self.assertEqual(a.upload(w.path(T,F),w.fixture()),'0xABC123');self.assertEqual(seen[0].headers['If-None-Match'],'*')
        self.assertEqual(a.read(w.path(T,F),'0xABC123',w.sha(w.fixture())),w.fixture());self.assertEqual(seen[1].headers['If-Match'],'"0xABC123"')
        with self.assertRaises(RuntimeError):a.read(w.path(T,F),'0xABC123','a'*64)
    def test_blob_retry_existing(self):
        def handler(req):
            if req.method=='PUT':return httpx.Response(412)
            return httpx.Response(200,headers={'etag':'"0xABC123"'},content=b'wrong')
        a=w.Azure('x',http=httpx.Client(transport=httpx.MockTransport(handler)),credential=Credential())
        with self.assertRaises(RuntimeError):a.upload(w.path(T,F),w.fixture())
    def test_scan_query_and_partial_error(self):
        workspace=str(uuid.uuid4())
        def handler(req):
            self.assertEqual(req.url.host,'api.loganalytics.azure.com');self.assertIn(URI,json.loads(req.content)['query'])
            return httpx.Response(200,json={'tables':[{'columns':[{'name':k} for k in CLEAN],'rows':[list(CLEAN.values())]}]})
        a=w.Azure('x',workspace,credential=Credential(),http=httpx.Client(transport=httpx.MockTransport(handler)))
        self.assertEqual(a.scan(w.path(T,F),'0xABC123')[0],'CLEAN')
        a.http=httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'error':{'code':'PartialError'},'tables':[]})))
        with self.assertRaises(RuntimeError):a.scan(w.path(T,F),'0xABC123')
    def test_queue_metadata_only(self):
        msg={'id':str(uuid.uuid4()),'tenant_id':T,'file_id':F}; lock=w.SB+'extraction/messages/1/abc';seen=[]
        def handler(req):
            seen.append(req)
            if req.url.path.endswith('/head'):return httpx.Response(201,json=msg,headers={'Location':lock})
            return httpx.Response(201 if req.method=='POST' else 200)
        a=w.Azure('x',credential=Credential(),http=httpx.Client(transport=httpx.MockTransport(handler)))
        a.send(dict(msg,secret='never send'));self.assertEqual(json.loads(seen[0].content),msg)
        self.assertEqual(a.receive(),(msg,lock));a.settle(lock);self.assertEqual(seen[-1].method,'DELETE')
        a.http=httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(201,json=msg,headers={'Location':'https://evil.invalid/extraction/messages/1/abc'})))
        with self.assertRaises(RuntimeError):a.receive()
    def test_invalid_queue_rejected(self):
        with self.assertRaises(RuntimeError):w.Azure('x',queue='other',credential=Credential())
    def test_closed_route(self):
        app=FastAPI()
        with patch.dict(os.environ,{'BIDSMITH_SYNTHETIC_DOCUMENT_API':'YES'}):w.install(app,None,None,'catalog')
        self.assertEqual(TestClient(app).get(f'/v1/tenants/{T}/documents/{F}').status_code,404)
    def test_no_membership_rejected(self):
        class R:
            def mappings(self):return self
            def one_or_none(self):return None
        c=SimpleNamespace(execute=lambda *args:R())
        with self.assertRaises(HTTPException):w.membership(c,T,'a'*64,True)
    def test_viewer_rejected(self):
        class R:
            def mappings(self):return self
            def one_or_none(self):return {'user_id':F,'role':'viewer'}
        c=SimpleNamespace(execute=lambda *args:R())
        with self.assertRaises(HTTPException):w.membership(c,T,'a'*64,True)
        self.assertEqual(w.membership(c,T,'a'*64,False),F)
    def test_coverage_union_and_gaps(self):
        d=lambda n:START+dt.timedelta(days=n)
        windows=[(d(0).isoformat(),d(2).isoformat()),(d(1).isoformat(),d(3).isoformat()),(d(4).isoformat(),d(6).isoformat()),('bad','bad')]
        v=coverage(windows,d(0),d(6));self.assertEqual(v['missing_hours'],24);self.assertFalse(v['complete'])
        self.assertTrue(coverage(windows+[(d(3).isoformat(),d(4).isoformat())],d(0),d(6))['complete'])
    def test_queue_namespaces(self):
        a=w.Azure('x',queue='stage05-smoke-abcdef123456',credential=Credential());self.assertEqual(a.queue,'stage05-smoke-abcdef123456')
if __name__=='__main__':unittest.main()
