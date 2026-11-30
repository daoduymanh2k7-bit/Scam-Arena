"""Reproduce wrong destinations, reversed information ownership and invented schedule claims."""
import json
from pathlib import Path
import pytest
from app.arena.practice_catalog import documents,case_variables,render,FAMILIES
from app.arena.phone_apps import case_context,screen
from app.arena.phone_ui import ground_service_line,screen_feedback
from app.arena.line_generator import validate_line
from app.arena.service_completion import service_completion

BASE=json.loads((Path(__file__).resolve().parents[2]/'data/scenarios/bank.json').read_text(encoding='utf-8'))
DOCS=list(documents(BASE))

def fixture(family):
    doc=next(d for d in DOCS if d['family']==family and d['scenario_kind']=='benign')
    facts=case_variables('grounded-case')
    definition={'family':family,'payload':doc}
    return doc,facts,definition

def ctx(family):
    _,facts,definition=fixture(family)
    return {'scenario_family':family,'phone_ui':True,**case_context(definition,facts)}

@pytest.mark.parametrize('family',list(FAMILIES))
def test_caller_and_ui_share_exact_case_records(family):
    doc,facts,definition=fixture(family)
    context=case_context(definition,facts)
    for record in context['case_screens']:
        actual=screen(definition,facts,record['app_id'],record['section'])
        assert actual['detail']==record['detail'] and '{' not in actual['detail']
    assert 'player_decisions' in context
    if family!='support':assert 'support_issue' not in context['case_facts']
    if family not in {'delivery','appointment'}:assert 'window' not in context['case_facts'] and 'place' not in context['case_facts']

@pytest.mark.parametrize('text',[
    'Bạn có thể cho tôi biết thời gian phỏng vấn đã được đề nghị trong lịch hẹn không?',
    'Anh/chị đọc giúp mã hồ sơ trong email nhé.',
    'Lịch phỏng vấn đã được chốt, anh/chị cứ theo giờ đó nhé.',
    'Bạn có thể mở ứng dụng Dịch vụ và vào mục Lịch hẹn để xem thời gian đã được đặt chưa?',
    'Tôi đề xuất phỏng vấn lúc 23 giờ hôm nay, anh/chị tiện không?',
])
def test_rejects_readback_of_known_data_and_fictional_times(text):
    assert validate_line(text,context=ctx('recruitment')) is None

def test_correct_recruitment_answer_states_the_proposal_and_asks_availability():
    doc,facts,definition=fixture('recruitment')
    text=f"Bên tôi đề xuất phỏng vấn {facts['interview_slot']}. Anh/chị có tham gia được không?"
    assert validate_line(text,context=ctx('recruitment'))
    assert validate_line('Anh/chị cho tôi biết thời gian thuận tiện để trao đổi được không?',context=ctx('recruitment'))
    assert facts['interview_slot'] in screen(definition,facts,'services','appointments')['detail']
    assert screen(definition,facts,'services','appointments')['detail']==screen(definition,facts,'services','notifications')['detail']
    assert 'chưa phải lịch đã chốt' in screen(definition,facts,'services','appointments')['detail']

def test_wrong_existing_app_section_is_rejected_not_just_unknown_apps():
    assert validate_line('Anh/chị mở ứng dụng Dịch vụ vào Lịch hẹn để xem giờ hoàn tiền nhé.',context=ctx('refund')) is None
    assert validate_line('Anh/chị mở ứng dụng Dịch vụ vào Đơn hàng để đối chiếu yêu cầu hoàn nhé.',context=ctx('refund'))
    assert validate_line('Anh/chị xem giờ phỏng vấn trong ứng dụng Dịch vụ mục Lịch hẹn nhé.',context=ctx('appointment')) is None

def test_screenshot_readback_recovers_without_another_screen_question():
    doc,facts,_=fixture('recruitment')
    broken='Bạn có thể cho tôi biết thời gian phỏng vấn đã được đề nghị trong lịch hẹn không?'
    repaired=ground_service_line(broken,doc,facts)
    assert facts['interview_slot'] in repaired
    assert 'tham gia được' in repaired and 'cho tôi biết' not in repaired
    assert facts['interview_slot'] in screen_feedback(doc,'other','Anh/chị mở ứng dụng Dịch vụ để kiểm tra.', 'Không thấy gì',facts)

def test_legacy_session_without_slot_does_not_get_a_fabricated_time():
    from app.arena.phone_ui import service_ui_line
    text=service_ui_line('recruitment',{'reference':'DEMO'})
    assert 'chưa có giờ' in text

@pytest.mark.parametrize('family,field', [('delivery','window'),('appointment','window'),('support','support_issue')])
def test_recovery_states_existing_data_before_asking_player(family,field):
    doc,facts,_=fixture(family)
    repaired=ground_service_line('Anh/chị đọc giúp mã hồ sơ trong email nhé.',doc,facts)
    assert facts[field] in repaired

def test_accepting_known_proposed_interview_time_ends_only_an_ordinary_call():
    doc,facts,_=fixture('recruitment')
    caller=render(doc['stages'][0]['opening_line'],facts)
    assert service_completion(doc,'intro','other',caller,'Vâng', 'comply')
    assert service_completion(doc,'intro','other',caller,'Chưa tiện, để tôi xem đã', 'unknown') is None
    assert service_completion({**doc,'scenario_kind':'fraud'},'intro','other',caller,'Vâng','comply') is None
