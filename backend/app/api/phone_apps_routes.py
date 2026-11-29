from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from psycopg.types.json import Jsonb
from app.auth import get_current_user
from app.database import get_connection_pool
from app.arena import phone_apps

router=APIRouter(prefix='/api/voice/phone',tags=['simulated apps'])

class AppCheck(BaseModel):
    app_id: Literal['bank','services']
    section: Literal['overview','activity','orders','appointments','notifications','support']


def owned(cur,sid,uid,lock=False):
    cur.execute('''SELECT cs.ended_at,cs.abandoned_at,cs.world_state,cs.case_parameters,v.definition
                   FROM call_sessions cs JOIN scenario_versions v ON v.version_id=cs.scenario_version_id
                   WHERE cs.session_id=%s AND cs.user_id=%s AND cs.interaction_mode='call' '''+
                   ('FOR UPDATE OF cs' if lock else ''),(sid,uid))
    row=cur.fetchone()
    if not row:raise HTTPException(404,'Không tìm thấy điện thoại của cuộc gọi.')
    return row


@router.get('/{session_id}/apps')
def apps(session_id:UUID,response:Response,user=Depends(get_current_user)):
    with get_connection_pool().connection() as c,c.cursor() as cur:
        row=owned(cur,session_id,user['user_id'])
    response.headers['Cache-Control']='no-store'
    return {'apps':phone_apps.APPS,'sections':{k:[{'id':i,'name':n} for i,n in v] for k,v in phone_apps.SECTIONS.items()},
            'checks':phone_apps.context(row['world_state'])['phone_app_checks'],
            'ended':bool(row['ended_at'] or row['abandoned_at'])}


@router.post('/{session_id}/apps/check')
def check(session_id:UUID,body:AppCheck,user=Depends(get_current_user)):
    with get_connection_pool().connection() as c,c.cursor() as cur:
        row=owned(cur,session_id,user['user_id'],True)
        if row['ended_at'] or row['abandoned_at']:raise HTTPException(409,'Cuộc gọi đã kết thúc; không ghi thêm thao tác.')
        try:result=phone_apps.screen(row['definition'],row['case_parameters'],body.app_id,body.section)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
        checks=dict((row['world_state'] or {}).get('phone_app_checks',{}))
        checks[body.app_id+':'+body.section]=phone_apps.observation(result)
        cur.execute('UPDATE call_sessions SET world_state=world_state || %s WHERE session_id=%s',
                    (Jsonb({'phone_app_checks':checks}),session_id))
        if result['checked_context']:
            cur.execute("INSERT INTO practice_events(session_id,event_type) VALUES(%s,'check_context') ON CONFLICT DO NOTHING",(session_id,))
        if result['verified_official']:
            cur.execute("INSERT INTO practice_events(session_id,event_type) VALUES(%s,'verify_official') ON CONFLICT DO NOTHING",(session_id,))
    return result
