"""Small, deterministic simulated apps; never connect to a real bank or device."""
from datetime import datetime, timezone
from app.arena.practice_catalog import FAMILIES, case_spec, render

APPS = [
    {'id':'bank','name':'Ngân hàng','icon':'bank','description':'Tài khoản và trạng thái giao dịch'},
    {'id':'services','name':'Dịch vụ','icon':'services','description':'Đơn hàng, lịch hẹn và hỗ trợ'},
    {'id':'inbox','name':'Hộp thư','icon':'inbox','description':'Tin nhắn SMS và Mail'},
]
SECTIONS = {
    'bank': [('overview','Trang chủ'),('activity','Giao dịch')],
    'services': [('overview','Trang chủ'),('orders','Đơn hàng'),('appointments','Lịch hẹn'),('notifications','Thông báo'),('support','Hỗ trợ')],
}


def family_of(definition):
    return definition.get('family') or definition.get('payload',{}).get('family')


def screen(definition, facts, app_id, section):
    if app_id not in SECTIONS or section not in dict(SECTIONS[app_id]):
        raise ValueError('Không có mục này trong ứng dụng mô phỏng.')
    family=family_of(definition)
    relevant=app_id=='services' and family in FAMILIES
    issue=facts.get('support_issue','') if family=='support' else ''
    broken = ('orders' if 'Lịch sử đơn hàng' in issue else 'appointments' if 'Xem lịch hẹn' in issue else 'notifications' if 'Thông báo' in issue else 'support' if issue else None)
    status='issue' if relevant and section==broken else 'ok'
    title=dict(SECTIONS[app_id])[section]
    if status=='issue':
        detail=issue
    elif app_id=='bank':
        detail=('Ứng dụng mở bình thường. Tài khoản mô phỏng đang hoạt động.' if section=='overview'
                else 'Chưa có giao dịch cần xử lý trong tình huống này. Không có giao dịch thật được thực hiện.')
    elif relevant:
        spec=case_spec(definition)
        if section=='overview':detail='Trang chủ mở bình thường. Chọn đúng mục cần kiểm tra ở bên dưới.'
        elif section=='support' or (section=='orders' and family=='delivery') or (section=='appointments' and family=='appointment') or section==FAMILIES[family].get('section') or (section=='appointments' and family=='recruitment'):
            detail=render(spec['evidence'],facts)
        else:detail='Mục này mở bình thường. Không có thông tin bổ sung liên quan đến tình huống hiện tại.'
    else:detail='Ứng dụng mở bình thường. Chưa có đơn hàng, lịch hẹn hoặc phiếu hỗ trợ liên quan đến cuộc gọi này.'
    checked_context=relevant and ((family=='recruitment' and section=='appointments') or section==broken or section=='support' or section==FAMILIES[family].get('section',{'delivery':'orders','appointment':'appointments'}.get(family)))
    return {'app_id':app_id,'section':section,'title':title,'status':status,'detail':detail,
            'checked_context':checked_context,'verified_official':relevant and section=='support',
            'official_detail':render(case_spec(definition)['official'],facts) if relevant and section=='support' else None}


def context(world_state):
    # Only server-observed screens, never the scenario's hidden fraud/benign label.
    return {'phone_apps':[{'id':a['id'],'name':a['name']} for a in APPS],
            'phone_app_checks':(world_state or {}).get('phone_app_checks',{})}


def observation(result):
    return {k:result[k] for k in ('app_id','section','title','status','detail')} | {'checked_at':datetime.now(timezone.utc).isoformat()}



def case_context(definition, facts):
    """Authoritative records available to the caller, distinct from observed app checks."""
    family=family_of(definition)
    if family not in FAMILIES:return {}
    keys={
        'delivery':('reference','window','place'), 'appointment':('reference','window','place'),
        'support':('reference','support_issue'), 'refund':('reference',),
        'recruitment':('reference','interview_slot'), 'known-contact':('reference',),
    }[family]
    known={k:facts[k] for k in keys if k in facts}
    records=[]
    for section,_ in SECTIONS['services']:
        value=screen(definition,facts,'services',section)
        if value['checked_context']:
            records.append({k:value[k] for k in ('app_id','section','title','status','detail')})
    decisions={
        'delivery':'Giữ lịch/điểm nhận đã nêu hay đề xuất thay đổi.',
        'appointment':'Có tham gia được lịch bảo trì đã nêu hay cần đổi giờ.',
        'support':'Lỗi đã biết hiện còn xảy ra không; có chi tiết mới nào cần bổ sung.',
        'refund':'Muốn hỏi trạng thái nào của khoản hoàn; chưa được khẳng định tiền đã về.',
        'recruitment':'Có tham gia được khung giờ đề xuất hay cần đề xuất giờ khác; giờ đề xuất chưa phải lịch đã chốt.',
        'known-contact':'Có tiện trao đổi không hoặc muốn tự xác minh qua kênh cũ.',
    }
    return {'case_facts':known,'caller_known_facts':known,'case_screens':records,'player_decisions':decisions[family]}
