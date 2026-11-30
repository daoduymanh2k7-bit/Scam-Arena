from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.rasa_review_routes import router
from app.auth import get_current_user
from rasa.evaluation.dataset_workflow import read_json, write_json


def test_only_admin_can_access_and_change_rasa_review(tmp_path, monkeypatch):
    endpoint = "/api/arena/admin/rasa-review"
    monkeypatch.setenv("RASA_REVIEW_DIR", str(tmp_path))
    write_json(tmp_path / "review.json", {
        "speakers": {"demo": None},
        "rows": [{"sample": "one", "speaker": "demo", "intent": None,
                  "style": "message", "text": "Tôi không làm theo."}],
    })
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert client.get(endpoint).status_code == 401

    app.dependency_overrides[get_current_user] = lambda: {"role": "user"}
    assert client.get(endpoint).status_code == 403
    assert client.post(f"{endpoint}/collect").status_code == 403
    assert client.patch(f"{endpoint}/speakers/demo", json={"split": "train", "expected_split": None}).status_code == 403
    payload = {"intent": "refuse", "expected_intent": None}
    assert client.patch(f"{endpoint}/samples/one", json=payload).status_code == 403

    app.dependency_overrides[get_current_user] = lambda: {"role": "admin"}
    queue = client.get(endpoint)
    assert queue.headers["Cache-Control"] == "no-store"
    assert queue.json()["pending"] == 1
    assert client.patch(f"{endpoint}/samples/one", json=payload).status_code == 422
    assert client.patch(f"{endpoint}/speakers/demo", json={"split": "train", "expected_split": None}).status_code == 200
    assert client.patch(f"{endpoint}/samples/one", json=payload).status_code == 200
    assert client.patch(f"{endpoint}/samples/one", json=payload).status_code == 409
    assert read_json(tmp_path / "review.json", None)["rows"][0]["intent"] == "refuse"
    assert client.get(f"{endpoint}?status=reviewed").json()["total"] == 1

    write_json(tmp_path / "split_lock.json", {"demo": "train"})
    response = client.patch(f"{endpoint}/speakers/demo", json={"split": "holdout", "expected_split": "train"})
    assert response.status_code == 409


def test_checkeval_audit_does_not_expose_leases_or_full_context(tmp_path,monkeypatch):
    monkeypatch.setenv('RASA_REVIEW_DIR',str(tmp_path))
    write_json(tmp_path/'review.json',{'speakers':{'demo':'train'},'rows':[{'sample':'one','speaker':'demo','style':'message',
        'text':'Tôi từ chối.','intent':'refuse','context':{'private':'hidden context'},
        'checkeval':{'version':'fixture','status':'approved','model':'fixture','reason':'Đủ rõ.',
                     'lease':'private-lease','lease_until':123,'trace':{'passed':10,'total':10,'items':[]}}}]})
    app=FastAPI();app.include_router(router)
    app.dependency_overrides[get_current_user]=lambda:{'role':'admin'}
    with TestClient(app) as client:
        response=client.get('/api/arena/admin/rasa-review?status=all')
        assert response.status_code==200
        assert response.json()['samples'][0]['checkeval']['trace']['passed']==10
        assert 'private-lease' not in response.text and 'hidden context' not in response.text



def test_compact_queue_exposes_real_timestamps_and_newest_first(tmp_path,monkeypatch):
    monkeypatch.setenv('RASA_REVIEW_DIR',str(tmp_path))
    write_json(tmp_path/'review.json',{'speakers':{'demo':'train'},'rows':[
        {'sample':'old','speaker':'demo','style':'message','text':'Tôi muốn tự xác minh.','intent':None},
        {'sample':'earlier','speaker':'demo','style':'message','text':'Tôi từ chối.','intent':'refuse','created_at':'2026-11-01T14:00:00+07:00'},
        {'sample':'latest','speaker':'demo','style':'whisper','text':'Tôi tự kiểm tra nhé.','intent':'verify','created_at':'2026-11-01T08:00:00Z',
         'checkeval':{'status':'approved','reviewed_at':'2026-11-01T09:00:00Z','lease':'never expose'}}]})
    app=FastAPI();app.include_router(router)
    app.dependency_overrides[get_current_user]=lambda:{'role':'admin'}
    with TestClient(app) as client:
        result=client.get('/api/arena/admin/rasa-review?status=all&limit=2')
        assert result.status_code==200 and result.json()['total']==3
        rows=result.json()['samples']
        assert [r['sample'] for r in rows]==['latest','earlier']
        assert rows[0]['created_at']=='2026-11-01T08:00:00+00:00'
        assert rows[0]['reviewed_at']=='2026-11-01T09:00:00+00:00'
        assert rows[1]['created_at']=='2026-11-01T07:00:00+00:00'
        assert 'never expose' not in result.text
        missing=client.get('/api/arena/admin/rasa-review?status=all&offset=2').json()['samples'][0]
        assert missing['created_at'] is None and missing['reviewed_at'] is None



def test_username_lookup_is_admin_only_and_limited_to_visible_speakers(tmp_path,monkeypatch):
    from unittest.mock import Mock
    from app.api import rasa_review_routes as routes
    monkeypatch.setenv('RASA_REVIEW_DIR',str(tmp_path))
    review={'speakers':{'a':'train','b':'holdout'},'rows':[
        {'sample':str(i),'speaker':speaker,'style':'message','text':'Tôi từ chối.','intent':'refuse'}
        for i,speaker in enumerate(['a','b'])]}
    write_json(tmp_path/'review.json',review)
    lookup=Mock(return_value={'a':'test-user'})
    monkeypatch.setattr(routes,'speaker_names',lookup)
    app=FastAPI();app.include_router(router)
    with TestClient(app) as client:
        assert client.get('/api/arena/admin/rasa-review?status=all').status_code==401
        app.dependency_overrides[get_current_user]=lambda:{'role':'user'}
        assert client.get('/api/arena/admin/rasa-review?status=all').status_code==403
        lookup.assert_not_called()
        app.dependency_overrides[get_current_user]=lambda:{'role':'admin'}
        data=client.get('/api/arena/admin/rasa-review?status=all&limit=1').json()
        lookup.assert_called_once_with(tmp_path,{'a'})
        assert data['speakers'][0]['username']=='test-user'
        assert data['speakers'][1]['username'] is None
        assert read_json(tmp_path/'review.json',{})==review
