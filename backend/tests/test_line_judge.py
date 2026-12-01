from unittest.mock import patch
import asyncio
import pytest
from app.arena import line_judge as judge


def test_shared_worker_runs_each_reviewer_once_in_sequence(monkeypatch):
    from app.arena import rasa_checkeval, conversation_review
    seen = []
    monkeypatch.setattr(judge, 'run_once', lambda: seen.append('reply') or True)
    monkeypatch.setattr(rasa_checkeval, 'run_once', lambda: seen.append('rasa') or True)
    monkeypatch.setattr(conversation_review, 'run_once', lambda: seen.append('conversation') or True)
    real_sleep = asyncio.sleep
    calls = 0
    async def next_tick(seconds):
        nonlocal calls
        calls += 1
        if calls > 3:
            raise asyncio.CancelledError()
        await real_sleep(0)
    monkeypatch.setattr(judge.asyncio, 'sleep', next_tick)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(judge.worker())
    assert seen == ['reply', 'rasa', 'conversation']


def verdict(**changes):
    return {'checklist_version':judge.checkeval.VERSION,'decision':'approved','scope':'exact','reason':'Phù hợp bối cảnh',
            'criteria':{k:True for k in judge.CRITERIA},**changes}


def test_verdict_requires_all_versioned_atomic_boolean_checks():
    assert judge.valid_result(verdict())
    assert not judge.valid_result(verdict(criteria={k:'true' for k in judge.CRITERIA}))
    assert not judge.valid_result(verdict(criteria={**{k:True for k in judge.CRITERIA},'facts_supported':False}))
    assert not judge.valid_result(verdict(criteria={'grounded':True}))
    assert not judge.valid_result(verdict(scope='unrestricted'))
    assert not judge.valid_result(verdict(reason=''))
    assert judge.valid_result(verdict(decision='uncertain'))


def test_snapshot_masks_private_text_and_excludes_internal_provider_data():
    data=judge.snapshot({'interaction_mode':'call','player_text':'email me a@b.com mã 123456',
                         'recent_turns':[{'bot_line':'Số 123456789'}],'_api_key':'secret','_generated_model':'private'})
    assert 'a@b.com' not in str(data) and '123456' not in str(data) and 'secret' not in str(data)
    assert data['interaction_mode']=='call'
    assert judge.snapshot({'player_text':'a'*100001}) is None


def test_worker_does_not_touch_database_without_message_key_or_when_disabled(monkeypatch):
    monkeypatch.setenv('LINE_REVIEW_ENABLED','true')
    with patch.object(judge,'settings',return_value=('', 'fixture')),patch.object(judge,'get_connection_pool') as pool:
        assert not judge.run_once();pool.assert_not_called()
    monkeypatch.setenv('LINE_REVIEW_ENABLED','false')
    with patch.object(judge,'get_connection_pool') as pool:
        assert not judge.run_once();pool.assert_not_called()


def test_old_or_incomplete_checklist_cannot_be_used_or_reused():
    from app.arena.line_generator import _valid_cached
    assert not judge.valid_result(verdict(checklist_version='judge-v0'))
    line={'line_text':'Anh chị muốn trao đổi vào giờ nào?','judge_model':'fixture','judge_version':'old'}
    assert not _valid_cached(line,'Một câu khác',{})
    line['judge_version']=judge.checkeval.VERSION
    assert _valid_cached(line,'Một câu khác',{})
