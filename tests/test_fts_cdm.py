import unittest
from pipelines.fts import normalize
class TestFTS(unittest.TestCase):
    def test_stable_hash_and_source(self):
        a={'ocid':'synthetic-1','id':'release-1','date':'2030-01-01T00:00:00Z','tender':{'title':'Synthetic'}}
        row=normalize({'releases':[a]})[0]
        self.assertEqual(row['sha256'],normalize({'releases':[dict(reversed(list(a.items())))]})[0]['sha256'])
        self.assertEqual(row['source'],'find-a-tender')
        a['tender']['title']='Changed'
        self.assertNotEqual(row['sha256'],normalize({'releases':[a]})[0]['sha256'])
    def test_invalid(self):
        for bad in ({},{'releases':[{}]},{'releases':[{'ocid':'a','id':'b','date':'2030-01-01'}]}):
            with self.assertRaises(ValueError):normalize(bad)
if __name__=='__main__':unittest.main()
