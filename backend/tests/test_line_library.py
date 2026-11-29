from fastapi import FastAPI
from fastapi.testclient import TestClient
from unittest.mock import Mock
import pytest
from app.arena.line_library import describe
from app.api import arena_routes
from app.auth import get_current_user


def stored(**changes):
    return {'source':'llm','line_text':'Anh chị có thể kiểm tra lại giúp tôi.','enabled':True,'preference_score':0,
            'prompt_version':'test','has_context':True,'has_match_key':True,'intent':'verify',**changes}


def test_eligibility_is_preliminary_not_human_approval(monkeypatch):
    monkeypatch.setenv('LINE_PROMPT_VERSION','test')
    result=describe(stored(),{},'published')
    assert result=={'basic_check_passed':True,'cache_candidate':True,'cache_blockers':[]}
    assert describe({'source':'fixed'}, {}, 'published')=={}


@pytest.mark.parametrize('change,reason',[
    ({'enabled':False},'disabled'),({'preference_score':-1},'negative_preference'),
    ({'prompt_version':'old'},'old_prompt'),({'has_context':False},'missing_context'),
    ({'has_match_key':False},'missing_match_key'),({'intent':'unknown'},'unknown_intent'),
    ({'line_text':'Xem https://example.com ngay nhé'},'basic_check_failed'),
])
def test_explains_why_a_stored_line_cannot_be_reused(monkeypatch,change,reason):
    monkeypatch.setenv('LINE_PROMPT_VERSION','test')
    result=describe(stored(**change),{},'published')
    assert not result['cache_candidate'] and reason in result['cache_blockers']


def test_terminal_or_unpublished_scenario_excluded(monkeypatch):
    monkeypatch.setenv('LINE_PROMPT_VERSION','test')
    assert describe(stored(),{'is_terminal':True},'archived')['cache_blockers']==['terminal_node','scenario_not_published']


def test_graph_and_library_data_are_admin_only(monkeypatch):
    graph=Mock(return_value=[{'key':'fixture','nodes':[]}])
    monkeypatch.setattr(arena_routes.call_service,'list_admin_scenario_graphs',graph)
    app=FastAPI();app.include_router(arena_routes.router)
    with TestClient(app) as client:
        assert client.get('/api/arena/admin/scenarios/graphs').status_code==401
        app.dependency_overrides[get_current_user]=lambda:{'user_id':'fixture','role':'user'}
        assert client.get('/api/arena/admin/scenarios/graphs').status_code==403
        graph.assert_not_called()
        app.dependency_overrides[get_current_user]=lambda:{'user_id':'fixture','role':'admin'}
        response=client.get('/api/arena/admin/scenarios/graphs')
        assert response.status_code==200 and response.json()[0]['key']=='fixture'
