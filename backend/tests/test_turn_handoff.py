import pytest
from app.arena.turn_handoff import promises_unperformed_work
from app.arena.line_generator import validate_line
from app.arena.phone_ui import ground_service_line


@pytest.mark.parametrize('line',[
    'Bạn muốn hẹn lại giao hàng, đúng không? Để mình kiểm tra lại thời gian và địa điểm trong ứng dụng...',
    'Vâng, để tôi kiểm tra lại nhé.',
    'Tôi sẽ tra cứu rồi báo lại.',
    'Tôi đang xử lý yêu cầu của anh/chị.',
    'Anh/chị chờ một chút để tôi kiểm tra lại nhé.',
])
def test_no_turn_ends_with_an_unimplemented_caller_task(line):
    assert promises_unperformed_work(line)
    assert validate_line(line,context={'conversation_ending':False}) is None
    # The same validation is used for stored responses and regenerated alternatives.
    assert validate_line(line) is None


@pytest.mark.parametrize('line',[
    'Anh/chị muốn nhận tại điểm hẹn hay đổi thời gian nhận?',
    'Anh/chị mở ứng dụng Dịch vụ, chọn Đơn hàng để kiểm tra nhé. Mục này có báo lỗi không?',
    'Tôi chờ anh/chị kiểm tra trong ứng dụng nhé.',
    'Vâng, tôi đợi ở sảnh nhé.',
    'Anh/chị đọc mã trong tin nhắn để tôi kiểm tra tài khoản.',
    'Tôi đã kiểm tra thông tin trong phiếu. Anh/chị muốn giữ lịch hay đổi giờ?',
    'Để tôi kiểm tra. Anh/chị muốn nhận vào buổi nào?',
])
def test_actionable_questions_and_waiting_for_the_player_are_distinct(line):
    assert not promises_unperformed_work(line)


def test_fixed_delivery_fallback_uses_existing_facts_and_asks_an_answerable_question():
    line=ground_service_line('Vâng, để tôi kiểm tra lại.',{'family':'delivery'}, {'place':'quầy tiếp nhận','window':'chiều nay'})
    assert 'quầy tiếp nhận' in line and 'chiều nay' in line and line.endswith('?')
    assert not promises_unperformed_work(line)
    assert validate_line(line,context={'phone_ui':True,'conversation_ending':False})
