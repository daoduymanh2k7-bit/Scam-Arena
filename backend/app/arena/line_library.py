"""Explain preliminary cache eligibility without exposing player text or context hashes."""
import os
from app.arena.line_generator import validate_line


def describe(line,node,scenario_status):
    if line.get('source')!='llm':return {}
    basic_valid=bool(validate_line(line.get('line_text')))
    reasons=[]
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
