"""Explain preliminary cache eligibility without exposing player text or context hashes."""
import os
from app.arena.line_generator import validate_line


def describe(line,node,scenario_status):
    if line.get('source')!='llm':return {}
    basic_valid=bool(validate_line(line.get('line_text')))
    reasons=[]
    from app.arena.checkeval import VERSION
    if line.get('judge_model') and line.get('judge_version')!=VERSION:reasons.append('old_judge_checklist')
    status=line.get('review_status','legacy')
    if status=='pending':reasons.append('awaiting_review')
    if status=='rejected':reasons.append('review_rejected')
    if not basic_valid:reasons.append('basic_check_failed')
    if not line.get('enabled'):reasons.append('disabled')
    if line.get('preference_score',0)<0:reasons.append('negative_preference')
    if line.get('prompt_version')!=os.getenv('LINE_PROMPT_VERSION','v3'):reasons.append('old_prompt')
    if not line.get('has_context'):reasons.append('missing_context')
    if not line.get('has_match_key'):reasons.append('missing_match_key')
    if not line.get('intent') or line.get('intent')=='unknown':reasons.append('unknown_intent')
    if node.get('is_terminal'):reasons.append('terminal_node')
    if scenario_status!='published':reasons.append('scenario_not_published')
    return {'basic_check_passed':basic_valid,'cache_candidate':not reasons,'cache_blockers':reasons}


def store_generated(cursor, *, node_id, intent, is_reprompt, line, model, version, norm, fingerprint, depends_on_context, sample=None, review_context=None):
    """Archive validated output separately from permission to reuse it. No raw player text."""
    from psycopg.types.json import Jsonb
    cursor.execute("""INSERT INTO dialogue_lines(node_id,intent,is_reprompt,line_text,source,model,prompt_version,
        player_text_norm,cache_context_hash,review_status,depends_on_context,player_text_sample,review_context)
        VALUES(%s,%s,%s,%s,'llm',%s,%s,%s,%s,'pending',%s,%s,%s)
        ON CONFLICT DO NOTHING RETURNING line_id""",
        (node_id,intent,is_reprompt,line,model,version,norm,fingerprint,depends_on_context,sample if norm else None,Jsonb(review_context) if review_context else None))
    inserted=cursor.fetchone()
    if inserted:return inserted['line_id']
    cursor.execute("""SELECT line_id FROM dialogue_lines WHERE node_id=%s AND intent IS NOT DISTINCT FROM %s
        AND is_reprompt=%s AND source='llm' AND line_text=%s
        AND player_text_norm IS NOT DISTINCT FROM %s AND cache_context_hash IS NOT DISTINCT FROM %s""",
        (node_id,intent,is_reprompt,line,norm,fingerprint))
    existing=cursor.fetchone()
    return existing['line_id'] if existing else None


def review(line_id, decision, expected_status, reviewer):
    from app.database import get_connection_pool
    from fastapi import HTTPException
    with get_connection_pool().connection() as c,c.cursor() as cur:
        cur.execute("""SELECT l.*,COALESCE(l.cache_context_hash,'')<>'' AS has_context,
               COALESCE(l.player_text_norm,'')<>'' AS has_match_key,n.is_terminal,s.status,
               n.scenario_version_id=s.active_version_id AS active_version
            FROM dialogue_lines l JOIN dialogue_nodes n USING(node_id)
            JOIN scenarios s ON s.scenario_id=n.scenario_id WHERE l.line_id=%s AND l.source='llm' FOR UPDATE OF l""",(line_id,))
        row=cur.fetchone()
        if not row:raise HTTPException(404,'Không tìm thấy câu LLM.')
        if row['review_status']!=expected_status:raise HTTPException(409,'Trạng thái câu đã thay đổi. Hãy tải lại danh sách.')
        if decision=='approved':
            blockers=[r for r in describe(row,row,row['status'])['cache_blockers'] if r not in {'awaiting_review','review_rejected'}]
            if blockers or not row['active_version']:raise HTTPException(409,'Câu chưa đủ điều kiện kỹ thuật để dùng lại; không thể duyệt bỏ qua điều kiện này.')
        cur.execute('UPDATE dialogue_lines SET review_status=%s,reviewed_by=%s,reviewed_at=now() WHERE line_id=%s',
                    (decision,reviewer,line_id))
    return {'line_id':line_id,'review_status':decision}
