"""Owned simulated app checks in a disposable database; no model/API calls."""
import os,secrets
from unittest.mock import patch
from types import SimpleNamespace
from app.arena.line_generator import LineResult
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict,make_conninfo
from psycopg.types.json import Jsonb
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import database,auth
from app.arena import call_service
from app.api import phone_apps_routes as routes


def run():
    original=database.DATABASE_URL;admin=psycopg.connect(os.environ['DATABASE_URL'],autocommit=True)
    name='arena_apps_'+secrets.token_hex(5);created=False
    try:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)));created=True
        config=conninfo_to_dict(os.environ['DATABASE_URL']);config['dbname']=name
        database.DATABASE_URL=make_conninfo(**config);database.initialize_database()
        user,token=auth.register('apps-user','fixture-password');other,_=auth.register('other-user','fixture-password')
        sid=call_service.start_call('practice-support-ordinary-1',user['user_id'],'call').session_id
        sid2=call_service.start_call('practice-support-ordinary-1',other['user_id'],'call').session_id
        with database.get_connection_pool().connection() as c:
            c.execute('UPDATE call_sessions SET case_parameters=case_parameters || %s WHERE session_id=%s',
                      (Jsonb({'support_issue':'mục Lịch sử đơn hàng chỉ hiện màn hình trắng, dù trang chủ vẫn mở được'}),sid))
        app=FastAPI();app.include_router(routes.router)
        with TestClient(app) as client:
            url=f'/api/voice/phone/{sid}/apps'
            assert client.get(url).status_code==401
            client.cookies.set(auth.COOKIE_NAME,token)
            assert client.get(f'/api/voice/phone/{sid2}/apps').status_code==404
            assert client.post(f'/api/voice/phone/{sid2}/apps/check',json={'app_id':'services','section':'orders'}).status_code==404
            response=client.get(url);assert response.status_code==200 and response.headers['cache-control']=='no-store'
            assert len(response.json()['apps'])==3 and response.json()['checks']=={}
            assert 'scenario_kind' not in response.text and 'password' not in response.text
            assert client.post(url+'/check',json={'app_id':'bank','section':'orders'}).status_code==422
            assert client.post(url+'/check',json={'app_id':'gmail','section':'overview'}).status_code==422
            wrong=client.post(url+'/check',json={'app_id':'bank','section':'overview'}).json()
            assert wrong['status']=='ok' and not wrong['checked_context']
            with database.get_connection_pool().connection() as c:
                assert c.execute("SELECT count(*) AS n FROM practice_events WHERE session_id=%s AND event_type='check_context'",(sid,)).fetchone()['n']==0
            result=client.post(url+'/check',json={'app_id':'services','section':'orders'}).json()
            assert result['status']=='issue' and result['checked_context']
            assert client.post(url+'/check',json={'app_id':'services','section':'orders'}).json()==result
            def parallel(section):return routes.check(sid,routes.AppCheck(app_id='services',section=section),user)
            with ThreadPoolExecutor(2) as executor:list(executor.map(parallel,['notifications','appointments']))
            official=client.post(url+'/check',json={'app_id':'services','section':'support'}).json()
            assert official['verified_official'] and official['official_detail']
            checks=client.get(url).json()['checks'];assert len(checks)==5
            assert checks['services:orders']['status']=='issue' and checks['services:orders']['checked_at']
            captured=[]
            def reply(**kwargs):
                captured.append(kwargs['context'])
                return LineResult(kwargs['fixed_text'],None,'fixed',0)
            with patch.object(call_service,'detect_intent',return_value=SimpleNamespace(intent=SimpleNamespace(value='comply'),matched_rule='fixture')),patch.object(call_service,'resolve_bot_line',side_effect=reply):
                call_service.submit_turn(sid,'Tôi đang nghe đây',None,user['user_id'])
            assert captured and captured[0]['phone_app_checks']['services:orders']['status']=='issue'
            assert 'scenario_kind' not in captured[0]['phone_app_checks']
            with database.get_connection_pool().connection() as c:
                assert c.execute("SELECT count(*) AS n FROM practice_events WHERE session_id=%s AND event_type='check_context'",(sid,)).fetchone()['n']==1
                assert c.execute("SELECT count(*) AS n FROM practice_events WHERE session_id=%s AND event_type='verify_official'",(sid,)).fetchone()['n']==1
                assert c.execute('SELECT world_state FROM call_sessions WHERE session_id=%s',(sid2,)).fetchone()['world_state'].get('phone_app_checks') is None
                c.execute('UPDATE call_sessions SET ended_at=now() WHERE session_id=%s',(sid,))
            assert client.get(url).json()['ended']
            assert client.post(url+'/check',json={'app_id':'services','section':'orders'}).status_code==409
        print('PASS: three apps, auth/ownership, invalid destinations, correct-section evidence, stable errors, concurrent checks, isolation and ended-session guard')
    finally:
        database.close_database();database.DATABASE_URL=original
        if created:admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
        admin.close()

if __name__=='__main__':run()
