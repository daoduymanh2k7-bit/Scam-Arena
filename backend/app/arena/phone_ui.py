"""Keep service dialogue grounded in the simulated phone's actual screens."""
import re
from app.arena.normalization import normalize_phrase


def unsupported_screen_request(text):
    line=normalize_phrase(text)
    asks_screen=bool(re.search(r'man hinh.*(?:hien thi|hien gi)|(?:mo|vao) (?:ung dung|gmail|app)',line))
    if not asks_screen:return False
    # Named destinations now exist; vague or invented apps remain unsupported.
    if re.search(r'(?:ung dung|app) dich vu',line) and re.search(r'trang chu|don hang|lich hen|thong bao|ho tro',line):return False
    if re.search(r'(?:ung dung|app) ngan hang',line) and re.search(r'trang chu|giao dich|tai khoan',line):return False
    return True


def service_ui_line(family, facts, *, reading=False):
    if reading and family=='appointment':
        return f"Trong thư có lịch bảo trì {facts.get('window','đã hẹn')} tại {facts.get('place','điểm hẹn')}. Lịch này có đúng với lịch anh/chị đã đặt không?"
    if reading and family=='delivery':
        return 'Anh/chị xem thông tin đơn trong thư xác nhận nhé. Anh/chị muốn nhận tại điểm hẹn hay đổi thời gian nhận?'
    if reading and family=='support':
        return f"Phiếu ghi nhận: {facts.get('support_issue','lỗi đã nêu trong hồ sơ')}. Hiện lỗi vẫn còn hay đã dùng lại bình thường?"
    if family=='known-contact':
        return 'Bạn có thể xem ghi chú cuộc hẹn trong Hộp thư hoặc Dịch vụ → Thông báo của mô phỏng. Để xác minh mình là ai, bạn nên liên hệ lại qua kênh cũ đã biết.'
    if family=='recruitment':
        slot=facts.get('interview_slot')
        return (f'Bên tôi đề xuất phỏng vấn {slot}. Đây chưa phải lịch đã chốt; anh/chị tham gia được hay muốn đề xuất giờ khác?' if slot else 'Hồ sơ đang chờ trao đổi lịch; chưa có giờ phỏng vấn được ghi nhận. Anh/chị muốn hỏi phần nào về hồ sơ?')
    if family=='refund':
        return 'Yêu cầu hoàn tiền trên đơn hàng cũ vẫn đang xử lý, chưa có xác nhận tiền đã về. Anh/chị muốn hỏi gì về khoản hoàn?'
    section={'delivery':'Đơn hàng','appointment':'Lịch hẹn','support':'Hỗ trợ'}.get(family,'Trang chủ')
    if family=='support':
        issue=facts.get('support_issue','')
        section='Đơn hàng' if 'Lịch sử đơn hàng' in issue else 'Lịch hẹn' if 'Xem lịch hẹn' in issue else 'Thông báo' if 'Thông báo' in issue else 'Hỗ trợ'
    if family=='delivery':return f"Đơn hàng dự kiến giao {facts.get('window','theo lịch')} tại {facts.get('place','điểm hẹn đã ghi')}. Anh/chị muốn giữ lịch hay hẹn lại?"
    if family=='appointment':return f"Lịch bảo trì là {facts.get('window','theo lịch')} tại {facts.get('place','điểm hẹn')}. Anh/chị có thể đối chiếu trong Ứng dụng Dịch vụ → Lịch hẹn; mình giữ lịch này hay đổi giờ?"
    if family=='support':return f"Phiếu ghi nhận: {facts.get('support_issue','lỗi đã nêu trong hồ sơ')}. Anh/chị có thể đối chiếu trong Dịch vụ → {section}; lỗi hiện vẫn còn không?"
    return f'Anh/chị bấm Ứng dụng trên điện thoại mô phỏng, mở Dịch vụ rồi chọn {section} để kiểm tra nhé. Anh/chị thấy mục này hoạt động bình thường hay báo lỗi?'


def screen_feedback(payload, action, caller, player, facts):
    if action!='other' or payload.get('family') not in {'appointment','delivery','support','refund','recruitment','known-contact'}:
        return None
    previous=normalize_phrase(caller)
    if not re.search(r'man hinh|mo.*(?:ung dung|app)|(?:xem|kiem tra|doi chieu).*(?:lich|thu|ho so)',previous):
        return None
    text=normalize_phrase(player)
    if re.search(r'\b(?:gmail|email|mail|hop thu)\b',text):
        return service_ui_line(payload['family'],facts,reading=True)
    if re.search(r'khong (?:thay|co|hien)|mo o dau|ung dung nao|bam (?:o dau|cho nao)|hien thi gi',text):
        return service_ui_line(payload['family'],facts)
    return None


def ground_service_line(text, payload, facts):
    from app.arena.turn_handoff import promises_unperformed_work
    from app.arena.phone_apps import case_context
    from app.arena.service_facts import unsupported_case_claim
    context=case_context({'family':payload.get('family'),'payload':payload},facts)
    context['scenario_family']=payload.get('family')
    if unsupported_case_claim(text,context):return service_ui_line(payload['family'],facts)
    if payload.get('family') in {'appointment','delivery','support','refund','recruitment','known-contact'} and promises_unperformed_work(text):
        if payload['family']=='delivery':
            return f"Điểm nhận dự kiến là {facts.get('place','điểm hẹn đã ghi trong ứng dụng')}, {facts.get('window','theo khung giờ đã hẹn')}. Anh/chị muốn giữ lịch này hay đề xuất thời gian khác?"
        return service_ui_line(payload['family'],facts)
    if payload.get('family') in {'appointment','delivery','support','refund','recruitment','known-contact'} and unsupported_screen_request(text):
        return service_ui_line(payload['family'],facts)
    return text
