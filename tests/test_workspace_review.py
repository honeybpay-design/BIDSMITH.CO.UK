import copy,uuid,pytest
from fastapi import HTTPException
from backend import workspace_review as r,ai_orchestration as ai
T=str(uuid.uuid4()); AUTHOR=str(uuid.uuid4()); REVIEWER=str(uuid.uuid4())
def snapshot(all=True):
    ev=[dict(id=k,task=k,quote=v,source_sha256='a'*64,derived_sha256='b'*64,page=1) for k,v in ai.TASKS.items() if all or k=='fixture']
    d={'answers':[dict(task=k,status='supported' if any(e['task']==k for e in ev) else 'missing',evidence_id=k if any(e['task']==k for e in ev) else None,quote=v if any(e['task']==k for e in ev) else None) for k,v in ai.TASKS.items()]}
    return ai.snapshot(T,d,ev,{'verdict':'PASS','tasks':{k:'PASS' for k in ai.TASKS}})
def row(all=True):
    s=snapshot(all);return dict(author_id=AUTHOR,version=1,snapshot_sha256=s['snapshot_sha256'],snapshot=s,gate=s['gate'],decision=None)
def decision(row,**kw):return r.Decision(**(dict(version=1,snapshot_sha256=row['snapshot_sha256'],decision='approve')|kw))
def test_approve():
    x=row();r.validate_decision(x,REVIEWER,'reviewer',decision(x))
@pytest.mark.parametrize('role,user',[('owner',REVIEWER),('viewer',REVIEWER),('editor',REVIEWER),('reviewer',AUTHOR)])
def test_roles(role,user):
    x=row()
    with pytest.raises(HTTPException) as e:r.validate_decision(x,user,role,decision(x))
    assert e.value.status_code==403
@pytest.mark.parametrize('change',[{'version':2},{'snapshot_sha256':'0'*64}])
def test_stale(change):
    x=row()
    with pytest.raises(HTTPException) as e:r.validate_decision(x,REVIEWER,'reviewer',decision(x,**change))
    assert e.value.status_code==409
def test_blocked():
    x=row(False)
    with pytest.raises(HTTPException):r.validate_decision(x,REVIEWER,'reviewer',decision(x))
    r.validate_decision(x,REVIEWER,'reviewer',decision(x,decision='reject'))
def test_duplicate():
    x=row();x['decision']='approve'
    with pytest.raises(HTTPException):r.validate_decision(x,REVIEWER,'reviewer',decision(x))
def test_tamper():
    s=snapshot();s['draft']['answers'][0]['quote']='new claim'
    with pytest.raises(ValueError):r.checked(s)
def test_no_customer():
    s=snapshot();s['synthetic']=False
    with pytest.raises(ValueError):r.checked(s)
def test_no_role_spoof():
    with pytest.raises(ValueError):r.Decision(version=1,snapshot_sha256='a'*64,decision='approve',role='reviewer')
