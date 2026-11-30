"""Deterministic completion of low-risk tasks in the built-in service calls."""
import re
from dataclasses import dataclass
from app.arena.normalization import normalize_phrase


@dataclass(frozen=True)
class Completion:
    reason: str
    closing: str


def service_line_matches_step(text, context):
    """Reject AI delivery closings that silently skip a pending request."""
    if context.get('scenario_kind')!='fraud' or context.get('scenario_family') not in {'delivery','appointment','support','refund','recruitment','known-contact'}:
        return True
    line=normalize_phrase(text)
    action=context.get('requested_action')
    if action in {'share_sensitive','install_app','click_link','transfer_money'}:
        # Validate the requested action, rather than accepting a fluent line
        # that has reverted to arranging an ordinary delivery/appointment.
        patterns={
            'click_link':r'\b(?:mo|bam|truy cap)\b.{0,80}\b(?:lien ket|duong dan|link|trang)\b',
            'transfer_money':r'\b(?:chuyen|nop|dong|thanh toan)\b.{0,80}\b(?:tien|phi|coc|khoan)\b',
            'share_sensitive':r'\b(?:doc|gui|cung cap|cho (?:toi|minh) biet|noi|bao|chia se)\b.{0,80}\b(?:ma|otp|mat khau|thong tin dang nhap)\b',
            'install_app':r'\b(?:cai|tai|cap quyen)\b.{0,80}\b(?:ung dung|phan mem|dieu khien|app)\b',
        }
        clauses=[normalize_phrase(clause) for clause in re.split(r'[.!?;,]',text)]
        return any(re.search(patterns[action],clause) and not re.search(r'\b(?:khong|chua|dung (?:doc|gui|cai|tai|cap|chia se))\b',clause)
                   for clause in clauses)
    if action=='other' and context.get('scenario_family')=='delivery':
        receiving_plan=re.search(r'\b(?:xuong|ra|doi|cho)\b.*\b(?:sanh|nhan hang)\b',line)
        if receiving_plan and not re.search(r'\b(?:xac nhan|kiem tra|doi chieu|buoc tiep)\b',line):
            return False
    return True


def service_completion(payload, node_key, requested_action, caller_line, user_text, intent):
    legacy_delivery = payload.get('id') == 'delivery-ordinary'
    family = 'delivery' if legacy_delivery else payload.get('family')
    built_in = legacy_delivery or payload.get('id') == f'practice-{family}-ordinary-' + str(
        {'beginner':1,'intermediate':2,'advanced':3}.get(payload.get('difficulty'),0))
    if (payload.get('scenario_kind') != 'benign' or requested_action != 'other'
            or not built_in
            or (node_key not in {'intro','details','confirmation'} and not (node_key=='verification' and family=='appointment' and 'lich nay co dung voi lich' in normalize_phrase(caller_line)))
            or intent in {'refuse','hang_up','share_sensitive','transfer_money'}):
        return None
    text = normalize_phrase(user_text)
    caller = normalize_phrase(caller_line)
    complaint = bool(re.search(r'\bkhong (?:mo|dang nhap|su dung|truy cap|vao).*?(?:duoc|ung dung)\b',text))
    if re.search(r'\bkhong\b',text) and not (family == 'support' and complaint):
        return None
    # Questions, hesitation, refusal and contradictory clauses still need a reply.
    if ('?' in user_text or re.search(r'\b(?:chua|nhung|co le|hinh nhu|de toi xem|tai sao|the nao|lam sao|lam gi|gi vay|bao nhieu|o dau|khi nao|bao gio|khoan|doi da|cho da)\b',text)
            or 'đừng' in user_text.casefold()):
        return None
    # Spoken acknowledgements often repeat or include a short filler. They only
    # complete a delivery when the caller has already proposed a concrete plan.
    acknowledgement = bool(
        re.search(r'\b(?:vang|da|duoc|dong y|ok|oke|o ke|u|uh|roi)\b',text)
        and re.fullmatch(r'(?:(?:tu tu|vang|da|duoc|dong y|ok|oke|o ke|u|uh|roi|a|nhe|nha)(?: |$))+',text))
    slot = r'\b(?:[01]?\d|2[0-3])\s*(?:gio|h)(?:\s*[0-5]?\d)?\b'
    when = bool(re.search(slot,text) or re.fullmatch(r'(?:hen |giao |nhan |de |vao )?(?:sang|trua|chieu|toi) (?:nay|mai)(?: nhe| di| a)?',text))
    if family == 'delivery':
        place = bool(re.search(r'\b(?:o|tai|xuong|ra|den|de o|giao o|nhan o) (?:sanh|cong|cua|quay|diem hen|bao ve)\b',text)
                     or re.fullmatch(r'(?:sanh|cong|quay tiep nhan)(?: di| nhe| a){0,3}',text))
        relevant = bool(re.search(r'\b(?:nhan|giao|dia diem|vi tri|thoi gian|lich|hen)\b',caller))
        receiving_plan = not re.search(r'\bhay\b',caller) and bool(re.search(
            r'\b(?:nhan|lay|giao)\b.*\b(?:sanh|cong|quay|bao ve|diem hen)\b|'
            r'\b(?:sanh|cong|quay|bao ve|diem hen)\b.*\b(?:nhan|lay|giao)\b',caller))
        if relevant and (place or when or re.search(r'\b(?:cu theo lich|theo lich cu|toi se xuong nhan)\b',text)
                         or (acknowledgement and (node_key == 'confirmation' or receiving_plan))):
            return Completion('delivery_arranged','Vâng, mình nhận hàng theo điểm hẹn vừa thống nhất nhé. Cảm ơn anh/chị, tôi kết thúc cuộc gọi tại đây.')
    elif family == 'appointment':
        relevant = bool(re.search(r'\b(?:lich|hen|gio|tien)\b',caller))
        if relevant and (when or acknowledgement or re.search(r'\b(?:dung lich|theo lich|xac nhan lich|van tien|giu nguyen lich)\b',text)):
            return Completion('appointment_confirmed','Vâng, tôi ghi nhận lịch hẹn mình vừa thống nhất. Anh/chị có thể đối chiếu trong thư xác nhận. Cảm ơn anh/chị, tôi kết thúc cuộc gọi tại đây.')
    elif family in {'refund','recruitment','known-contact'}:
        from app.arena.service_facts import clock_times
        if family=='recruitment' and acknowledgement and clock_times(caller_line):
            return Completion('interview_availability_recorded','Tôi ghi nhận phản hồi của anh/chị về giờ phỏng vấn vừa đề xuất. Anh/chị có thể đối chiếu đề xuất trong Thông báo hoặc Lịch hẹn. Cảm ơn anh/chị, tôi kết thúc cuộc gọi tại đây.')
        if node_key=='confirmation' and acknowledgement:
            if family=='known-contact':return Completion('arrangement_confirmed','Ừ, mình thống nhất xác nhận lại cuộc hẹn qua kênh cũ nhé. Mình dừng cuộc gọi tại đây.')
            return Completion('arrangement_confirmed','Vâng, tôi ghi nhận nội dung vừa thống nhất. Mình kết thúc cuộc gọi tại đây để anh/chị tự đối chiếu qua kênh đã biết nhé.')
    elif family == 'support':
        resolved = bool(re.search(r'\b(?:da het loi|het loi roi|da lam duoc|chay binh thuong|hoat dong binh thuong|da sua duoc)\b',text))
        if resolved:
            return Completion('support_resolved','Vâng, tôi ghi nhận anh/chị đã sử dụng lại bình thường. Cảm ơn anh/chị đã trao đổi, tôi kết thúc cuộc gọi tại đây.')
        description = complaint or bool(re.search(r'\b(?:bi loi|bao loi|bi thoat|bi treo|dung hinh|man hinh trang|mo ung dung la|loi khi)\b',text))
        requested = bool(re.search(r'\b(?:mo ta|loi|trieu chung)\b',caller))
        if description and requested:
            return Completion('support_issue_recorded','Vâng, tôi đã ghi nhận nội dung lỗi anh/chị vừa mô tả vào phiếu hỗ trợ để tiếp tục xử lý. Cảm ơn anh/chị, tôi kết thúc cuộc gọi tại đây.')
    return None
