"""Verify read-only admin line metadata against a disposable PostgreSQL database."""
import os
import secrets
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict,make_conninfo
from app import database
from app.arena import call_service


def run():
    admin=psycopg.connect(os.environ['DATABASE_URL'],autocommit=True)
    original=database.DATABASE_URL;name='arena_line_library_'+secrets.token_hex(5);created=False
    try:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)));created=True
        config=conninfo_to_dict(os.environ['DATABASE_URL']);config['dbname']=name
        database.DATABASE_URL=make_conninfo(**config);database.initialize_database()
        with database.get_connection_pool().connection() as c:
            node=c.execute("""SELECT n.node_id,n.node_key,n.scenario_id,s.scenario_name FROM dialogue_nodes n
              JOIN scenarios s ON n.scenario_version_id=s.active_version_id
              WHERE NOT n.is_terminal AND NOT n.is_start AND s.status='published'
              ORDER BY n.node_id LIMIT 1""").fetchone()
            line=c.execute("""INSERT INTO dialogue_lines(node_id,intent,is_reprompt,line_text,source,model,prompt_version,
                player_text_norm,player_text_sample,cache_context_hash,use_count) VALUES(%s,'verify',false,%s,'llm','fixture-model',%s,%s,%s,%s,3)
                RETURNING line_id""",(node['node_id'],'Anh chị có thể kiểm tra lại giúp tôi.',os.getenv('LINE_PROMPT_VERSION','v3'),
                'private player sample','Liên hệ a@b.com mã 123456','private-context-hash')).fetchone()
        def find():
            scenario=next(s for s in call_service.list_admin_scenario_graphs() if s['key']==node['scenario_name'])
            stage=next(n for n in scenario['nodes'] if n['node_id']==node['node_id'])
            return next(l for l in stage['lines'] if l['line_id']==line['line_id'])
        value=find()
        assert value['cache_candidate'] and value['basic_check_passed'] and value['use_count']==3
        assert value['model']=='fixture-model' and value['created_at']
        assert 'player_text_sample' not in value and 'player_text_norm' not in value and 'cache_context_hash' not in value
        assert 'private player sample' not in str(value) and 'private-context-hash' not in str(value)
        assert value['trigger_source']=='sample' and '[email]' in value['trigger_text'] and '****' in value['trigger_text']
        assert 'a@b.com' not in str(value) and '123456' not in str(value)
        with database.get_connection_pool().connection() as c:
            c.execute('UPDATE dialogue_lines SET enabled=false,preference_score=-1 WHERE line_id=%s',(line['line_id'],))
        changed=find()
        from app.arena.llm_catalog import catalog,detail
        global_list=catalog(limit=1)
        with database.get_connection_pool().connection() as c:
            expected=c.execute("SELECT count(*) AS n FROM dialogue_lines WHERE source='llm'").fetchone()['n']
        assert global_list['total']==expected and len(global_list['rows'])<=1
        assert global_list['rows'][0]['created_at']
        record=detail(line['line_id'])
        assert '[email]' in record['trigger_text'] and '123456' not in str(record)
        assert 'player_text_sample' not in record and 'cache_context_hash' not in record and 'review_context' not in record
        assert catalog(query='Anh chị có thể kiểm tra lại giúp tôi.')['total']>=1
        assert catalog(query='%')['total']==0
        assert all(r['review_status']=='approved' for r in catalog(state='approved')['rows'])
        assert all(r['scenario_key']==node['scenario_name'] for r in catalog(scenario=node['scenario_name'])['rows'])
        assert not changed['cache_candidate'] and 'disabled' in changed['cache_blockers'] and 'negative_preference' in changed['cache_blockers']
        from unittest.mock import patch
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app import auth
        from app.api import arena_routes
        from app.arena import line_generator as lg
        manager,token=auth.register('line-review-manager','fixture-only-password')
        with database.get_connection_pool().connection() as c:
            c.execute("UPDATE app_users SET role='admin' WHERE user_id=%s",(manager['user_id'],))
        session=call_service.start_call(node['scenario_name'],manager['user_id'],'call')
        args=dict(scenario_id=node['scenario_id'],
                  session_id=session.session_id,target_node=node['node_id'],intent='verify',
                  user_text_masked='Tôi muốn kiểm tra lại',original_user_text='Tôi muốn kiểm tra lại',
                  fixed_text='Anh chị có muốn nói rõ hơn không?',is_reprompt=False)
        version=os.getenv('LINE_PROMPT_VERSION','v3')
        app=FastAPI();app.include_router(arena_routes.router)
        def resolve(detail='same'):
            return lg.resolve_bot_line(**args,context={'interaction_mode':'call','available_messages':[{'channel':'email','subject':detail}]})
        with patch.object(lg,'_config',return_value=(True,True,'fixture-model',version,5,1)),patch.object(lg,'_request_line',return_value='Anh chị muốn trao đổi vào thời gian nào?') as generate,TestClient(app) as client:
            client.cookies.set(auth.COOKIE_NAME,token)
            first=resolve();again=resolve()
            assert first.source==again.source=='llm' and first.line_id==again.line_id and first.line_id
            assert generate.call_count==2
            with database.get_connection_pool().connection() as c:
                saved=c.execute('SELECT * FROM dialogue_lines WHERE line_id=%s',(first.line_id,)).fetchone()
                assert saved['review_status']=='pending' and saved['depends_on_context'] and saved['use_count']==0
                assert saved['player_text_sample']==args['user_text_masked']
            path=f'/api/arena/admin/lines/{first.line_id}/review'
            assert client.post(path,json={'decision':'approved','expected_status':'pending'}).status_code==200
            assert client.post(path,json={'decision':'approved','expected_status':'pending'}).status_code==409
            cached=resolve();assert cached.source=='cache_exact' and cached.line_id==first.line_id
            assert generate.call_count==2
            different=resolve('changed message');assert different.source=='llm' and different.line_id!=first.line_id
            assert generate.call_count==3
            assert client.post(path,json={'decision':'rejected','expected_status':'approved'}).status_code==200
            rejected=resolve();assert rejected.source=='llm' and generate.call_count==4
            assert client.post(f"/api/arena/admin/lines/{line['line_id']}/review",json={'decision':'approved','expected_status':'legacy'}).status_code==409
        from app.arena import line_judge as judge
        criteria={k:True for k in judge.CRITERIA}
        def judge_response(*args,**kwargs):
            assert args[1]['interaction_mode']=='message'
            assert args[1]['context']['requested_action']
            return {'checklist_version':judge.checkeval.VERSION,'decision':'approved','scope':'semantic','criteria':criteria,'reason':'Phù hợp theo bối cảnh.'},'message-fixture-model'
        with patch.object(judge,'settings',return_value=('fixture-key','message-fixture-model')),patch.object(judge,'request_json',side_effect=judge_response) as api,patch.dict(os.environ,{'LINE_REVIEW_ENABLED':'true'}):
            assert judge.run_once()
            with database.get_connection_pool().connection() as c:
                audited=c.execute('SELECT * FROM dialogue_lines WHERE line_id=%s',(different.line_id,)).fetchone()
                assert audited['review_status']=='approved' and audited['judge_scope']=='exact'
                assert audited['judge_model']=='message-fixture-model' and audited['reviewed_by'] is None and audited['reviewed_at']
                c.execute("UPDATE dialogue_lines SET review_status='pending',judge_attempts=0,judge_next_attempt_at=now() WHERE line_id=%s",(different.line_id,))
            uncertain={'checklist_version':judge.checkeval.VERSION,'decision':'uncertain','scope':'exact','criteria':criteria,'reason':'Chưa đủ căn cứ.'}
            api.side_effect=None;api.return_value=(uncertain,'message-fixture-model')
            for attempt in range(1,4):
                assert judge.run_once()
                with database.get_connection_pool().connection() as c:
                    audited=c.execute('SELECT * FROM dialogue_lines WHERE line_id=%s',(different.line_id,)).fetchone()
                    assert audited['judge_attempts']==attempt
                    assert audited['review_status']==('pending' if attempt<3 else 'rejected')
                    c.execute('UPDATE dialogue_lines SET judge_next_attempt_at=now() WHERE line_id=%s',(different.line_id,))
            with database.get_connection_pool().connection() as c:
                c.execute("UPDATE dialogue_lines SET review_status='pending',judge_attempts=0,judge_next_attempt_at=now() WHERE line_id=%s",(different.line_id,))
            api.side_effect=TimeoutError('fixture timeout')
            assert judge.run_once()
            with database.get_connection_pool().connection() as c:
                audited=c.execute('SELECT * FROM dialogue_lines WHERE line_id=%s',(different.line_id,)).fetchone()
                assert audited['review_status']=='pending' and audited['judge_lease'] is None
                c.execute('UPDATE dialogue_lines SET judge_next_attempt_at=now() WHERE line_id=%s',(different.line_id,))
            def feedback_during_evaluation(*args,**kwargs):
                with database.get_connection_pool().connection() as c:
                    c.execute('UPDATE dialogue_lines SET preference_score=-1 WHERE line_id=%s',(different.line_id,))
                return judge_response(*args,**kwargs)
            api.side_effect=feedback_during_evaluation
            assert judge.run_once()
            with database.get_connection_pool().connection() as c:
                audited=c.execute('SELECT * FROM dialogue_lines WHERE line_id=%s',(different.line_id,)).fetchone()
                assert audited['review_status']=='rejected' and audited['judge_reason']=='technical_conditions_changed'
                c.execute("UPDATE dialogue_lines SET review_status='pending',judge_attempts=3,judge_lease_until=now()-interval '1 second' WHERE line_id=%s",(different.line_id,))
            calls=api.call_count;assert not judge.run_once();assert api.call_count==calls
            with database.get_connection_pool().connection() as c:
                assert c.execute('SELECT review_status FROM dialogue_lines WHERE line_id=%s',(different.line_id,)).fetchone()['review_status']=='rejected'
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from types import SimpleNamespace
        from app.arena import rasa_checkeval,checkeval
        from rasa.evaluation.dataset_workflow import read_json
        from app.arena.line_generator import LineResult
        with patch.object(call_service,'detect_intent',return_value=SimpleNamespace(intent=SimpleNamespace(value='refuse'),matched_rule='fixture')),patch.object(call_service,'resolve_bot_line',side_effect=lambda **kw:LineResult(kw['fixed_text'],None,'fixed',0)):
            call_service.submit_turn(session.session_id,'Tôi không muốn làm theo hướng dẫn này.',None,manager['user_id'])
        with TemporaryDirectory() as folder,patch.object(rasa_checkeval,'workspace',return_value=Path(folder)),patch.object(rasa_checkeval,'settings',return_value=('fixture-key','fixture-model')),patch.object(rasa_checkeval,'request_json',return_value=({'checklist_version':checkeval.VERSION,'decision':'approved','intent':'refuse','criteria':{k:True for k in checkeval.INTENT},'reason':'Từ chối rõ ràng.'},'message-fixture-model')):
            assert rasa_checkeval.run_once()
            queue=read_json(Path(folder)/'review.json',{})
            assert len(queue['rows'])==1
            sample=queue['rows'][0]
            assert sample['intent']=='refuse' and sample['context']['caller_line']
            assert sample['checkeval']['trace']['passed']==len(checkeval.INTENT)
            assert manager['user_id'] not in str(queue)
            from app.api.rasa_review_routes import speaker_names
            names=speaker_names(Path(folder),{sample['speaker']})
            assert names=={sample['speaker']:'line-review-manager'}
            assert 'line-review-manager' not in str(read_json(Path(folder)/'review.json',{}))
            assert sample['speaker'] in queue['speakers'] and queue['speakers'][sample['speaker']] in {'train','holdout'}
        print('PASS: database collection with original caller context, automatic Rasa CheckEval label, pseudonymization and speaker split')
        print('PASS: message-mode judge, automatic decision/audit, exact contextual scope, bounded uncertainty/API retry, concurrent feedback and interrupted-job recovery')
        print('PASS: contextual output archived pending, deduplicated per context, review auth/state, approved exact reuse, changed context and rejection excluded')
        print('PASS: current-version line metadata, model/use count/time, eligibility updates masked admin trigger samples and no raw sample/context-hash exposure')
    finally:
        database.close_database();database.DATABASE_URL=original
        if created:admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
        admin.close()


if __name__=='__main__':run()
