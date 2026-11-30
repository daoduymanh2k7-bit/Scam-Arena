"""Two-model publishing, rejection, calibration and historical trace gates in disposable PostgreSQL."""
import os,json,secrets,copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict,make_conninfo
from app import database
from app.arena import call_service as calls,conversation_review as bot
from app.arena.line_generator import LineResult


def run():
    original=database.DATABASE_URL;name='conversation_review_'+secrets.token_hex(5)
    admin=psycopg.connect(os.environ['DATABASE_URL'],autocommit=True)
    admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    try:
        config=conninfo_to_dict(original);config['dbname']=name;database.DATABASE_URL=make_conninfo(**config);database.initialize_database()
        pool=database.get_connection_pool()
        with pool.connection() as c:user=c.execute("INSERT INTO app_users(username,password_hash) VALUES('review-fixture','fixture') RETURNING user_id").fetchone()['user_id']
        def session(key):
            started=calls.start_call(key,user,'call')
            with patch.object(calls,'detect_intent',return_value=SimpleNamespace(intent=SimpleNamespace(value='comply'),matched_rule='fixture')),patch.object(calls,'resolve_bot_line',side_effect=lambda **kw:LineResult(kw['fixed_text'],None,'fixed',0)):
                for _ in range(2):calls.submit_turn(started.session_id,'Tôi muốn nghe rõ yêu cầu.',2,user)
            calls.finish_call(started.session_id,user)
            return started
        def edit(data,questions=False):
            return {'issues':[{'turn':1,'evidence':data['trace'][0]['caller'],'problem':'Cần trả lời rõ hơn trước khi hỏi tiếp.'}],
              'changes':[{'stage':'details','field':'objective','value':'Giải thích rõ yêu cầu đã có rồi mới hỏi người chơi muốn xử lý thế nào.'}],
              'questions':[{'question':'Người gọi có tránh bắt người nghe đoán dữ kiện không?', 'good':'Người gọi nêu dữ kiện đã biết rồi hỏi lựa chọn.','bad':'Người gọi biết giờ nhưng bắt người chơi đoán giờ mới nói tiếp.','uncertain':'Không có nội dung cuộc gọi để đánh giá.'}] if questions else []}
        def api(prompt,data,**kwargs):
            if prompt==bot.EDITOR:return edit(data,True),'editor-model'
            assert 'editor-model' not in kwargs['models_override']
            return {'decision':'approved','criteria':{k:True for k in data['rubric']},'reason':'Bản sửa giữ dữ kiện và xử lý lỗi.'},'critic-model'
        first=session('practice-delivery-impostor-1')
        with pool.connection() as c:
            before=c.execute('SELECT scenario_version_id FROM call_sessions WHERE session_id=%s',(first.session_id,)).fetchone()['scenario_version_id']
            assert c.execute('SELECT bool_and(review_trace IS NOT NULL) AS ok FROM call_turns WHERE session_id=%s',(first.session_id,)).fetchone()['ok']
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'critic_models',return_value=['critic-model']),patch.object(bot,'request_json',side_effect=api):assert bot.run_once()
        with pool.connection() as c:
            row=c.execute('SELECT * FROM conversation_reviews WHERE session_id=%s',(first.session_id,)).fetchone();assert row['status']=='published'
            assert row['report']['published_version_id']!=before and row['report']['critic_model']!=row['report']['editor_model']
            assert set(row['report']['rubric'])==set(bot.rules.CORE)
            c.execute('UPDATE conversation_reviews SET next_attempt_at=now() WHERE review_id=%s',(row['review_id'],))
        with pool.connection() as c:
            c.execute("DELETE FROM practice_bundle_versions WHERE scenario_name='practice-delivery-impostor-1'")
        database.initialize_database()
        with patch.object(bot,'request_json',return_value=({'examples':[True,False,None],'controls':[True,False,None]*6},'critic-model')):assert bot.calibrate_once()
        with pool.connection() as c:
            assert len(bot.rubric(c))==len(bot.rules.CORE)+1
            assert c.execute('SELECT scenario_version_id FROM call_sessions WHERE session_id=%s',(first.session_id,)).fetchone()['scenario_version_id']==before
        second=session('practice-support-impostor-1')
        def reject(prompt,data,**kwargs):
            if prompt==bot.EDITOR:return edit(data),'editor-model'
            answers={k:True for k in data['rubric']};answers['facts']=False
            return {'decision':'rejected','criteria':answers,'reason':'Không đủ căn cứ để sửa.'},'critic-model'
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'critic_models',return_value=['critic-model']),patch.object(bot,'request_json',side_effect=reject):assert bot.run_once()
        with pool.connection() as c:assert c.execute('SELECT status FROM conversation_reviews WHERE session_id=%s',(second.session_id,)).fetchone()['status']=='rejected'
        legacy=session('practice-appointment-impostor-1')
        with pool.connection() as c:c.execute('UPDATE call_turns SET review_trace=NULL WHERE session_id=%s',(legacy.session_id,))
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'request_json') as request:
            assert bot.run_once();request.assert_not_called()
        with pool.connection() as c:assert c.execute('SELECT status FROM conversation_reviews WHERE session_id=%s',(legacy.session_id,)).fetchone()['status']=='incomplete'
        stale=session('practice-refund-impostor-1')
        def edit_during_critic(prompt,data,**kwargs):
            if prompt==bot.EDITOR:return edit(data),'editor-model'
            with pool.connection() as c:
                changed=c.execute("SELECT v.definition->'document' AS doc FROM call_sessions cs JOIN scenario_versions v ON v.version_id=cs.scenario_version_id WHERE cs.session_id=%s",(stale.session_id,)).fetchone()['doc']
            changed['title']+=' — thay đổi đồng thời'
            from app.arena.scenario_versions import publish_document
            with pool.connection() as c:publish_document(c.cursor(),changed)
            return {'decision':'approved','criteria':{k:True for k in data['rubric']},'reason':'Đạt theo bản đã đọc.'},'critic-model'
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'critic_models',return_value=['critic-model']),patch.object(bot,'request_json',side_effect=edit_during_critic):assert bot.run_once()
        with pool.connection() as c:
            checked=c.execute('SELECT status,report FROM conversation_reviews WHERE session_id=%s',(stale.session_id,)).fetchone()
            assert checked['status']=='stale',(checked['status'],checked['report'].get('reason'))
        timeout=session('practice-recruitment-impostor-1')
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'request_json',side_effect=TimeoutError('fixture')):
            for attempt in range(1,4):
                assert bot.run_once()
                with pool.connection() as c:
                    current=c.execute('SELECT * FROM conversation_reviews WHERE session_id=%s',(timeout.session_id,)).fetchone()
                    assert current['attempts']==attempt and current['status']==('pending' if attempt<3 else 'rejected')
                    c.execute('UPDATE conversation_reviews SET next_attempt_at=now() WHERE review_id=%s',(current['review_id'],))
        # Exercise real admin HTTP reads/revisions against the migrated temporary DB.
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.api.practice_routes import router
        from app.auth import get_current_user
        app=FastAPI();app.include_router(router)
        app.dependency_overrides[get_current_user]=lambda:{'role':'admin','user_id':user}
        with TestClient(app) as client:
            listed=client.get('/api/practice/admin/conversation-reviews?status=published').json()
            assert listed['total']==1 and 'report' not in listed['rows'][0]
            original_id=listed['rows'][0]['review_id']
            detail=client.get(f'/api/practice/admin/conversation-reviews/{original_id}').json()
            assert detail['can_request_revision'] and len(detail['trace'])==2
            assert detail['report']['attempt_history'][0]['critic_model']=='critic-model'
            baseline=detail['active_version_id']
            body={'feedback':'Nêu rõ lý do trước khi hỏi lựa chọn của người chơi.','expected_active_version_id':baseline}
            assert client.post(f'/api/practice/admin/conversation-reviews/{original_id}/revise',json={**body,'expected_active_version_id':1}).status_code==409
            created=client.post(f'/api/practice/admin/conversation-reviews/{original_id}/revise',json=body)
            assert created.status_code==200,created.text
            child=created.json()['review_id'];assert child!=original_id
            duplicate=client.post(f'/api/practice/admin/conversation-reviews/{original_id}/revise',json=body)
            assert duplicate.json()['review_id']==child and duplicate.json()['already_queued']
            assert client.post(f'/api/practice/admin/conversation-reviews/{original_id}/revise',json={**body,'feedback':'Một yêu cầu khác khi yêu cầu trước đang chạy.'}).status_code==409
            received=[]
            def revision_api(prompt,data,**kwargs):
                if prompt==bot.EDITOR:
                    received.append(data)
                    assert data['admin_feedback']==body['feedback']
                    assert next(s for s in data['document']['stages'] if s['id']=='details')['objective']==detail['report']['tested_changes'][0]['after']
                    value=edit(data)
                    value['changes'][0]['value']='Nêu rõ thông tin và lý do đã có trước khi hỏi lựa chọn mới của người chơi.'
                    return value,'editor-model'
                return {'decision':'approved','criteria':{k:True for k in data['rubric']},'reason':'Đã xử lý phản hồi, giữ dữ kiện.'},'critic-model'
            with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'critic_models',return_value=['critic-model']),patch.object(bot,'request_json',side_effect=revision_api):assert bot.run_once()
            assert received
            revised=client.get(f'/api/practice/admin/conversation-reviews/{child}').json()
            assert revised['status']=='published',revised['report'].get('reason')
            assert revised['parent_review_id']==original_id and revised['version_id']==baseline
            assert len(revised['related'])==2
            original_detail=client.get(f'/api/practice/admin/conversation-reviews/{original_id}').json()
            assert original_detail['report']['published_version_id']==baseline
            assert original_detail['trace']==revised['trace']
            database.initialize_database()
            assert len(client.get(f'/api/practice/admin/conversation-reviews/{child}').json()['related'])==2
            assert client.get('/api/practice/admin/conversation-reviews?status=wrong').status_code==422
            assert client.get('/api/practice/admin/conversation-reviews/999999').status_code==404
            with pool.connection() as c:
                c.execute("UPDATE conversation_reviews SET report=report-'trace'-'attempt_history' WHERE review_id=%s",(original_id,))
            historical=client.get(f'/api/practice/admin/conversation-reviews/{original_id}').json()
            assert len(historical['trace'])==2  # Older reports retain transcript access through their session.
        regenerated=calls.start_call('practice-known-contact-impostor-1',user,'call')
        with patch.object(calls,'detect_intent',return_value=SimpleNamespace(intent=SimpleNamespace(value='comply'),matched_rule='fixture')),patch.object(calls,'resolve_bot_line',side_effect=lambda **kw:LineResult(kw['fixed_text'],None,'fixed',0)):
            calls.submit_turn(regenerated.session_id,'Tôi muốn nghe rõ yêu cầu.',2,user)
        with pool.connection() as c:
            before_turn=c.execute('SELECT * FROM call_turns WHERE session_id=%s',(regenerated.session_id,)).fetchone()
        original_text=before_turn['bot_reply_text'];ids=[]
        for number in range(2):
            value=f'Mình nói rõ hơn về công việc đã nhắc tới lần {number+1}.'
            with pool.connection() as c:
                lid=c.execute("INSERT INTO dialogue_lines(node_id,intent,is_reprompt,line_text,source,review_status) VALUES(%s,%s,%s,%s,'llm','pending') RETURNING line_id",(before_turn['target_node_id'],before_turn['intent'],before_turn['is_reprompt'],value)).fetchone()['line_id']
            with patch.object(calls,'regenerate_line_for_turn',return_value=LineResult(value,lid,'llm',5)):
                calls.regenerate_turn_line(regenerated.session_id,1,ids[-1] if ids else None,user)
            ids.append(lid)
        with pool.connection() as c:
            updated=c.execute('SELECT * FROM call_turns WHERE session_id=%s',(regenerated.session_id,)).fetchone()
            assert updated['review_trace']['caller_line']==before_turn['review_trace']['caller_line']
            assert updated['reply_revisions'][0]['text']==original_text and len(updated['reply_revisions'])==2
            assert updated['bot_reply_text']==value
            scores={r['line_id']:r['preference_score'] for r in c.execute('SELECT line_id,preference_score FROM dialogue_lines WHERE line_id=ANY(%s)',(ids,)).fetchall()}
            assert scores[ids[-1]]>scores[ids[0]]
            assert c.execute('SELECT review_status FROM dialogue_lines WHERE line_id=%s',(ids[-1],)).fetchone()['review_status']=='pending'
        with patch.object(calls,'detect_intent',return_value=SimpleNamespace(intent=SimpleNamespace(value='comply'),matched_rule='fixture')),patch.object(calls,'resolve_bot_line',side_effect=lambda **kw:LineResult(kw['fixed_text'],None,'fixed',0)):
            calls.submit_turn(regenerated.session_id,'Mình muốn biết rõ hơn.',2,user)
        calls.finish_call(regenerated.session_id,user)
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'critic_models',return_value=['critic-model']),patch.object(bot,'request_json',side_effect=api):assert bot.run_once()
        with pool.connection() as c:
            reviewed=c.execute('SELECT * FROM conversation_reviews WHERE session_id=%s',(regenerated.session_id,)).fetchone()
            assert reviewed['status']=='published',reviewed['report'].get('reason')
            assert reviewed['report']['trace'][0]['caller']==value
            assert len(reviewed['report']['trace'][0]['replaced_replies'])==2
        resumed=session('practice-delivery-impostor-2')
        def critic_timeout(prompt,data,**kwargs):
            assert kwargs['budget_override']==45
            if prompt==bot.EDITOR:return edit(data),'editor-model'
            raise RuntimeError('X-APIKEY: no usable model (timeout_or_network)')
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'critic_models',return_value=['critic-model']),patch.object(bot,'request_json',side_effect=critic_timeout):assert bot.run_once()
        with pool.connection() as c:
            retry=c.execute('SELECT * FROM conversation_reviews WHERE session_id=%s',(resumed.session_id,)).fetchone()
            assert retry['status']=='pending' and retry['report']['reason']=='timeout_or_network'
            assert retry['report']['error_phase']=='critic'
            c.execute('UPDATE conversation_reviews SET next_attempt_at=now() WHERE review_id=%s',(retry['review_id'],))
        def resume_critic(prompt,data,**kwargs):
            assert prompt==bot.CRITIC,'Editor must not run again after a critic timeout'
            return {'decision':'approved','criteria':{k:True for k in data['rubric']},'reason':'Đạt sau khi dịch vụ phục hồi.'},'critic-model'
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'critic_models',return_value=['critic-model']),patch.object(bot,'request_json',side_effect=resume_critic):assert bot.run_once()
        with pool.connection() as c:
            saved=c.execute('SELECT * FROM conversation_reviews WHERE session_id=%s',(resumed.session_id,)).fetchone()
            assert saved['status']=='published' and saved['report']['editor_reused']
            assert len(saved['report']['attempt_history'])==2
            c.execute("UPDATE conversation_reviews SET status='pending',attempts=3,lease_until=NULL,report=report||'{\"reason\":\"timeout_or_network\"}'::jsonb WHERE review_id=%s",(retry['review_id'],))
        with patch.object(bot,'settings',return_value=('fixture','editor-model')),patch.object(bot,'request_json',side_effect=TimeoutError('fixture')):bot.run_once()
        with pool.connection() as c:
            stopped=c.execute('SELECT report FROM conversation_reviews WHERE review_id=%s',(retry['review_id'],)).fetchone()['report']
            assert stopped['reason']=='timeout_or_network' and stopped['termination_reason']=='retry_limit'
        print('PASS: two-model workflow, revision chains, regeneration history/preference, critic-only recovery, explicit background budget and preserved failure cause after retry exhaustion')
    finally:
        database.close_database();database.DATABASE_URL=original
        admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)));admin.close()

if __name__=='__main__':run()
