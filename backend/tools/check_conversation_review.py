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
        print('PASS: per-turn traces, distinct editor/critic, immutable core rubric, validated publication, preserved sessions, delayed question calibration, critic rejection and incomplete-history exclusion')
    finally:
        database.close_database();database.DATABASE_URL=original
        admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)));admin.close()

if __name__=='__main__':run()
