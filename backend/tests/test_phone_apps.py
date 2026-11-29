import pytest
from app.arena.phone_apps import APPS,screen,context
from app.arena.phone_ui import ground_service_line
from app.arena.line_generator import validate_line


def definition(family='support'):
    return {'family':family,'payload':{}}


@pytest.mark.parametrize('issue,section',[
    ('mục Lịch sử đơn hàng chỉ hiện màn hình trắng, dù trang chủ vẫn mở được','orders'),
    ('nút Xem lịch hẹn không phản hồi khi bấm, dù các mục khác vẫn dùng được','appointments'),
    ('ứng dụng tự đóng khi mở mục Thông báo, còn trang chủ vẫn hoạt động','notifications'),
])
def test_only_reported_service_section_fails_and_bank_stays_independent(issue,section):
    facts={'support_issue':issue}
    result=screen(definition(),facts,'services',section)
    assert result['status']=='issue' and result['detail']==issue and result['checked_context']
    assert screen(definition(),facts,'services','overview')['status']=='ok'
    assert screen(definition(),facts,'bank','overview')['status']=='ok'
    assert not screen(definition(),facts,'bank','overview')['checked_context']
    assert screen(definition(),facts,'services',section)==result


def test_wrong_section_does_not_count_as_inspecting_the_scenario():
    assert not screen(definition(),{'support_issue':'Lịch sử đơn hàng bị lỗi'},'services','appointments')['checked_context']
    assert screen(definition('delivery'),{},'services','orders')['checked_context']
    assert screen(definition('appointment'),{},'services','appointments')['checked_context']


def test_invalid_app_and_section_are_rejected():
    with pytest.raises(ValueError):screen(definition(),{},'gmail','overview')
    with pytest.raises(ValueError):screen(definition(),{},'bank','orders')


def test_only_three_apps_and_no_hidden_scenario_truth_in_llm_context():
    assert [a['id'] for a in APPS]==['bank','services','inbox']
    state={'phone_app_checks':{'services:orders':{'status':'issue'}},'scenario_kind':'fraud','other_secret':'hidden'}
    result=context(state)
    assert result['phone_app_checks']==state['phone_app_checks']
    assert 'scenario_kind' not in str(result) and 'other_secret' not in str(result)


def test_specific_existing_app_requests_pass_but_vague_or_invented_destinations_do_not():
    assert validate_line('Anh/chị mở ứng dụng Dịch vụ, chọn Đơn hàng để kiểm tra nhé.',context={'phone_ui':True})
    assert validate_line('Anh/chị mở ứng dụng Ngân hàng, chọn Giao dịch để kiểm tra nhé.',context={'phone_ui':True,'scenario_category':'ngân hàng'})
    assert validate_line('Anh/chị mở ứng dụng đặt lịch đã dùng trước đó, màn hình hiện gì?',context={'phone_ui':True}) is None
    line=ground_service_line('Anh/chị mở ứng dụng đã dùng trước đó, màn hình hiện gì?',{'family':'support'},{'support_issue':'nút Xem lịch hẹn không phản hồi'})
    assert 'Dịch vụ' in line and 'Lịch hẹn' in line


def test_official_support_is_a_real_destination_and_cache_fingerprint_tracks_checks():
    from app.arena.line_generator import context_cache_key
    result=screen(definition(),{'support_issue':'Lịch sử đơn hàng bị lỗi'},'services','support')
    assert result['verified_official'] and result['official_detail']
    assert not screen(definition(),{},'bank','overview')['verified_official']
    assert context_cache_key(context({}))!=context_cache_key(context({'phone_app_checks':{'services:orders':{'status':'issue'}}}))


def test_custom_support_issue_is_visible_without_inventing_other_failures():
    facts={'support_issue':'Không mở được phiếu hỗ trợ của tôi'}
    assert screen(definition(),facts,'services','support')['status']=='issue'
    assert screen(definition(),facts,'services','overview')['status']=='ok'
