import json
from unittest.mock import Mock
import pytest
from app.arena import checkeval,rasa_checkeval as bot
from rasa.evaluation.dataset_workflow import read_json,write_json,workspace_lock,prepare
from app.arena.normalization import normalize_phrase


def verdict(label='refuse',decision='approved',**changes):
    return {'checklist_version':checkeval.VERSION,'decision':decision,'intent':label,
            'criteria':{key:True for key in checkeval.INTENT},'reason':'Nhãn phù hợp câu gốc.',**changes}


def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('RASA_CHECKEVAL_ENABLED','true')
    monkeypatch.setattr(bot,'workspace',lambda:tmp_path)
    monkeypatch.setattr(bot,'settings',lambda mode:('fixture','model'))
    monkeypatch.setattr(bot,'collect',lambda path:None)
    review={'speakers':{'speaker-a':None},'rows':[{'sample':'one','speaker':'speaker-a','style':'message',
        'text':'Tôi không đồng ý làm theo.','intent':None,'context':{'caller_line':'Anh chị đồng ý làm theo hướng dẫn không?',
        'requested_action':'other','player_text':'Tôi không đồng ý làm theo.'}}]}
    write_json(tmp_path/'review.json',review)
    return review


def test_strict_checklist_version_boolean_completeness_and_unknown_rejection():
    assert checkeval.valid(verdict(),checkeval.INTENT,intent=True)
    assert not checkeval.valid(verdict('unknown'),checkeval.INTENT,intent=True)
    assert not checkeval.valid(verdict(checklist_version='old'),checkeval.INTENT,intent=True)
    assert not checkeval.valid(verdict(criteria={'text_understandable':True}),checkeval.INTENT,intent=True)
    assert not checkeval.valid(verdict(criteria={**verdict()['criteria'],'negation_preserved':False}),checkeval.INTENT,intent=True)
    assert not checkeval.valid(verdict(criteria={k:1 for k in checkeval.INTENT}),checkeval.INTENT,intent=True)


def test_auto_label_does_not_hold_file_lock_during_api_and_preserves_text(tmp_path,monkeypatch):
    original=setup(tmp_path,monkeypatch)
    def evaluate(*args,**kwargs):
        with workspace_lock(tmp_path):pass
        assert args[1]['interaction_mode']=='message' and 'intent' not in args[1]['context']
        assert not (tmp_path/'.workflow-lock').exists()
        return verdict(),'message-fixture'
    monkeypatch.setattr(bot,'request_json',evaluate)
    assert bot.run_once()
    result=read_json(tmp_path/'review.json',{})
    row=result['rows'][0]
    assert row['intent']=='refuse' and row['text']==original['rows'][0]['text']
    assert row['checkeval']['trace']['passed']==len(checkeval.INTENT)
    assert row['checkeval']['model']=='message-fixture'
    assert result['speakers']['speaker-a'] in {'train','holdout'}
    assert not bot.run_once()


def test_uncertain_retries_then_skips_without_training(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    api=Mock(return_value=(verdict('unknown','uncertain'),'message-fixture'));monkeypatch.setattr(bot,'request_json',api)
    for i in range(1,4):
        assert bot.run_once()
        review=read_json(tmp_path/'review.json',{});row=review['rows'][0]
        assert row['checkeval']['attempts']==i
        assert row['intent']==('skip' if i==3 else None)
        row['checkeval']['next_attempt']=0;write_json(tmp_path/'review.json',review)
    assert not bot.run_once();assert api.call_count==3
    assert read_json(tmp_path/'checkeval-candidate.json',{})['status']=='not_ready'


def test_expired_third_lease_is_excluded_without_more_api_calls(tmp_path,monkeypatch):
    review=setup(tmp_path,monkeypatch)
    review['rows'][0]['checkeval']={'version':checkeval.VERSION,'status':'pending','attempts':3,'lease_until':0}
    write_json(tmp_path/'review.json',review);api=Mock();monkeypatch.setattr(bot,'request_json',api)
    assert not bot.run_once();api.assert_not_called()
    assert read_json(tmp_path/'review.json',{})['rows'][0]['intent']=='skip'


def test_changed_sample_during_api_cannot_receive_stale_label(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    def evaluate(*a,**kw):
        with workspace_lock(tmp_path):
            review=read_json(tmp_path/'review.json',{});review['rows'][0]['text']='Tôi đồng ý.';write_json(tmp_path/'review.json',review)
        return verdict(),'fixture'
    monkeypatch.setattr(bot,'request_json',evaluate)
    assert bot.run_once()
    assert read_json(tmp_path/'review.json',{})['rows'][0]['intent'] is None


def test_export_keeps_split_lock_and_removes_cross_split_duplicates(tmp_path):
    audit={'version':checkeval.VERSION,'status':'approved'}
    review={'speakers':{'a':'train','b':'holdout'},'rows':[
        {'sample':str(i),'speaker':speaker,'style':'message','text':text,'intent':'refuse','checkeval':audit}
        for i,(speaker,text) in enumerate([('a','Tôi xin từ chối yêu cầu này nhé.'),('b','Tôi không chấp nhận yêu cầu này đâu.'),
                                          ('a','Tôi chưa đồng ý đâu.'),('b','Tôi chưa đồng ý đâu.')])]}
    bot.export_candidate(tmp_path,review,{'a':'train','b':'holdout'})
    result=read_json(tmp_path/'checkeval-candidate.json',{})
    assert result['status']=='ready_for_evaluation'
    assert len(result['groups']['train'])==len(result['groups']['holdout'])==1
    assert set(r['speaker'] for r in result['groups']['train']).isdisjoint(r['speaker'] for r in result['groups']['holdout'])
    assert read_json(tmp_path/'split_lock.json',{})=={'a':'train','b':'holdout'}
    bot.assign_splits(review,{'a':'holdout'})
    assert review['speakers']['a']=='holdout'


def test_pending_checkeval_cannot_be_exported_even_with_external_label():
    review={'speakers':{'a':'train','b':'holdout'},'rows':[
        {'speaker':speaker,'sample':speaker,'text':'Một câu khác '+speaker,'intent':'refuse','style':'message',
         'checkeval':{'status':'pending'}} for speaker in ('a','b')]}
    with pytest.raises(ValueError):prepare(review,{},set(),normalize_phrase)



def test_collector_backfills_original_time_without_relabeling_old_sample(tmp_path):
    from datetime import datetime,timezone
    from rasa.evaluation.dataset_workflow import collect_rows,read_json
    collect_rows(tmp_path,[(31,'fixture-user','call','Tôi muốn tự kiểm tra.')])
    review=read_json(tmp_path/'review.json',{})
    review['rows'][0]['intent']='verify'
    write_json(tmp_path/'review.json',review)
    when=datetime(2026,11,1,8,0,tzinfo=timezone.utc)
    collect_rows(tmp_path,[(31,'fixture-user','call','Tôi muốn tự kiểm tra.',None,None,when)])
    restored=read_json(tmp_path/'review.json',{})['rows']
    assert len(restored)==1 and restored[0]['intent']=='verify'
    assert restored[0]['created_at']==when.isoformat()
    collect_rows(tmp_path,[(31,'fixture-user','call','Tôi muốn tự kiểm tra.',None,None,datetime.now(timezone.utc))])
    assert read_json(tmp_path/'review.json',{})['rows'][0]['created_at']==when.isoformat()
