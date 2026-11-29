"""Compact, admin-only catalog of LLM replies across all scenario versions."""
from app.database import get_connection_pool
from app.arena.conversation_memory import mask
from app.arena.line_library import describe

TRIGGER="COALESCE(NULLIF(l.player_text_sample,''),NULLIF(l.review_context->>'player_text',''),NULLIF(l.player_text_norm,''))"
BASE=''' FROM dialogue_lines l JOIN dialogue_nodes n USING(node_id)
         JOIN scenarios s ON s.scenario_id=n.scenario_id JOIN scenario_versions v ON v.version_id=n.scenario_version_id '''


def catalog(query='',state='all',scenario='',offset=0,limit=50):
    clauses=["l.source='llm'"];params=[]
    if state!='all':clauses.append('l.review_status=%s');params.append(state)
    if scenario:clauses.append('s.scenario_name=%s');params.append(scenario)
    if query:
        # Literal substring search, not a user-supplied SQL wildcard pattern.
        clauses.append(f"(position(lower(%s) in lower(l.line_text))>0 OR position(lower(%s) in lower(COALESCE({TRIGGER},'')))>0)");params.extend([query,query])
    where=' WHERE '+' AND '.join(clauses)
    with get_connection_pool().connection() as c:
        total=c.execute('SELECT count(*) AS n'+BASE+where,params).fetchone()['n']
        rows=c.execute(f'''SELECT l.line_id,l.line_text,l.review_status,l.use_count,l.created_at,{TRIGGER} AS trigger_text,
            s.scenario_name AS scenario_key,s.title AS scenario_title,v.revision,
            n.scenario_version_id=s.active_version_id AS active_version'''+BASE+where+
            ' ORDER BY l.line_id DESC LIMIT %s OFFSET %s',params+[limit,offset]).fetchall()
        scenarios=c.execute("SELECT DISTINCT s.scenario_name AS key,s.title"+BASE+" WHERE l.source='llm' ORDER BY s.title,s.scenario_name").fetchall()
    for row in rows:row['trigger_text']=mask(row['trigger_text'])[:1000] if row['trigger_text'] else None
    return {'rows':rows,'total':total,'offset':offset,'limit':limit,'scenarios':scenarios}


def detail(line_id):
    from fastapi import HTTPException
    with get_connection_pool().connection() as c:
        row=c.execute(f'''SELECT l.line_id,l.line_text,l.review_status,l.model,l.prompt_version,l.judge_model,l.judge_reason,
            l.judge_checklist,l.judge_version,l.judge_scope,l.judge_attempts,l.reviewed_at,l.created_at,l.use_count,
            l.preference_score,l.enabled,l.intent,l.is_reprompt,l.depends_on_context,{TRIGGER} AS trigger_text,
            COALESCE(l.cache_context_hash,'')<>'' AS has_context,COALESCE(l.player_text_norm,'')<>'' AS has_match_key,
            n.node_key,n.is_terminal,s.status,s.scenario_name AS scenario_key,s.title AS scenario_title,v.revision,
            n.scenario_version_id=s.active_version_id AS active_version,l.source'''+BASE+
            " WHERE l.line_id=%s AND l.source='llm'",(line_id,)).fetchone()
    if not row:raise HTTPException(404,'Không tìm thấy câu LLM.')
    row['trigger_text']=mask(row['trigger_text'])[:1000] if row['trigger_text'] else None
    row.update(describe(row,row,row['status']))
    if not row['active_version']:
        row['cache_candidate']=False;row['cache_blockers'].append('inactive_version')
    return row
