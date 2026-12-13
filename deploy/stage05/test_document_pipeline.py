import document_pipeline as p

def run():
    raw=p.fixture(['Synthetic bid: insurance GBP 5000000.','Synthetic bid: deadline 2030-01-15.'])
    assert b'/OpenAction' in raw
    derived,m=p.reconstruct(raw)
    assert b'/OpenAction' not in derived and m['original_sha256']==p.sha(raw) and m['derived_sha256']==p.sha(derived)
    assert len(m['page_map'])==2 and m['page_map'][1]['source_page']==2
    for data in (b'invalid',p.fixture(['test']*9)):
        try:p.reconstruct(data)
        except (RuntimeError,ValueError):pass
        else:raise AssertionError('Invalid input accepted')
    scope='lab-'+'a'*32
    r=p.page_evidence({'analyzeResult':{'pages':[{'pageNumber':1,'lines':[{'content':'insurance'}]},{'pageNumber':2,'lines':[{'content':'deadline'}]}]}},m,scope)
    assert r[0]['page']==1 and r[0]['sourceSha']==m['original_sha256'] and r[0]['id']!=r[1]['id']
    assert p.retrieval_query(scope,[0]*3072)['filter']==f"scope eq '{scope}'"
    try:p.retrieval_query("x' or true",[])
    except RuntimeError:pass
    else:raise AssertionError('Bad scope accepted')
    print('STAGE05_LOCAL_RECONSTRUCTION_EVIDENCE_PASS')
if __name__=='__main__':run()
