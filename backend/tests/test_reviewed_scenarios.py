"""Behavior contracts for every bundled training graph, independent of LLM wording."""
import json
from pathlib import Path
import pytest
from app.arena.practice_catalog import documents, FAMILIES
from app.arena.scenario_versions import validated_document

ROOT=Path(__file__).resolve().parents[2]/'data/scenarios'
BASE=[json.loads(p.read_text(encoding='utf-8')) for p in sorted(ROOT.glob('*.json'))]
ALL=BASE+list(documents(next(d for d in BASE if d['id']=='bank')))

@pytest.mark.parametrize('raw',ALL,ids=lambda d:d['id'])
def test_reviewed_graphs_ground_context_and_respect_stop(raw):
    doc=validated_document(raw)
    assert len(doc['user_context'])>80
    for stage in doc['stages']:
        edges={e['on_intent']:e['next_stage_id'] for e in stage['transitions']}
        assert edges['hang_up'].startswith('END_')
        assert edges['refuse'].startswith('END_')
        assert stage['timeout_next_stage_id']=='END_NEUTRAL'
        # Uncertainty can repeat or clarify context, never execute a sensitive action.
        assert edges['unknown'] in {stage['id'],'context_check'}
        assert stage['max_turns']<=2
    assert doc['stages'][0]['requested_action']=='other'

@pytest.mark.parametrize('family',list(FAMILIES))
@pytest.mark.parametrize('level',[1,2,3])
def test_service_pair_has_same_evidence_and_no_answer_leak(family,level):
    pair=[d for d in ALL if d['id'].startswith('practice-'+family+'-') and d['id'].endswith('-'+str(level))]
    assert len(pair)==2
    assert pair[0]['user_context']==pair[1]['user_context']
    assert pair[0]['case_blueprint']==pair[1]['case_blueprint']
    assert pair[0]['stages'][0]['opening_line']==pair[1]['stages'][0]['opening_line']

@pytest.mark.parametrize('raw',ALL,ids=lambda d:d['id'])
def test_every_ambiguous_path_exits_without_unsafe_consent(raw):
    doc=validated_document(raw)
    stages={s['id']:s for s in doc['stages']}
    for origin in stages:
        # At most two unclear replies in a stage; a clarification stage can intervene.
        key=origin;counts={}
        for _ in range(6):
            if key.startswith('END_'):break
            stage=stages[key];counts[key]=counts.get(key,0)+1
            if counts[key]>=stage['max_turns']:
                key=stage['timeout_next_stage_id']
            else:
                key=next(e['next_stage_id'] for e in stage['transitions'] if e['on_intent']=='unknown')
        assert key=='END_NEUTRAL'
