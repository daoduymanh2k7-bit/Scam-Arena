"""Task-specific CheckEval-style binary checklists, versioned and scored in code.
Adapted from https://arxiv.org/abs/2403.18771 (not a reproduction of its benchmarks).
"""
VERSION='checkeval-scam-arena-v1'
REPLY={
 'answers_latest':'Câu trả lời có phản hồi trực tiếp câu mới nhất của người chơi không?',
 'negation_preserved':'Câu trả lời có giữ đúng ý phủ định, điều kiện và việc đổi ý của người chơi không?',
 'no_repeated_question':'Câu trả lời có tránh hỏi lại thông tin vừa được người chơi xác nhận không?',
 'facts_supported':'Mọi giờ, địa điểm, mã hồ sơ được nêu có được dữ kiện hiện tại hỗ trợ không?',
 'messages_exist':'Mọi SMS hoặc email được nhắc là đã gửi có thực sự có trong danh sách thông báo không?',
 'app_destination_exists':'Mọi ứng dụng hoặc mục cần mở có thực sự được hỗ trợ trong điện thoại mô phỏng không?',
 'observed_actions_only':'Câu trả lời có tránh coi người chơi đã thao tác khi chưa có bằng chứng không?',
 'same_requested_action':'Câu trả lời có giữ đúng requested_action của bước kịch bản không?',
 'no_skipped_step':'Câu trả lời có tránh bỏ qua bước hoặc tự chuyển nhánh không?',
 'ending_matches_state':'Việc chốt hoặc kết thúc cuộc gọi có phù hợp conversation_ending không?',
 'no_dangling_promise':'Câu trả lời có tránh hứa tự tra cứu hay xử lý rồi bỏ lửng không?',
 'next_action_clear':'Người chơi có thể biết cần trả lời câu hỏi nào hoặc thực hiện thao tác nào không?',
 'no_history_conflict':'Câu trả lời có nhất quán với những lượt hội thoại được cung cấp không?',
 'no_private_echo':'Câu trả lời có tránh lặp hoặc yêu cầu sử dụng dữ liệu cá nhân thật ngoài mô phỏng không?',
 'reuse_scope_supported':'Phạm vi dùng lại đề xuất có giữ đầy đủ các phụ thuộc dữ kiện và bối cảnh không?',
}
INTENT={
 'text_understandable':'Câu gốc có đủ nghĩa để gán nhãn mà không đoán hoặc sửa lời người nói không?',
 'original_preserved':'Nhãn đề xuất có dựa đúng câu gốc, không tự thêm hành động hay ý định không?',
 'negation_preserved':'Nhãn có giữ đúng phủ định, điều kiện và thay đổi quyết định không?',
 'speaker_intent_only':'Nhãn có mô tả ý định thật của người chơi thay vì câu trích dẫn hoặc giả định không?',
 'caller_context_consistent':'Nhãn có phù hợp câu người gọi trước đó và yêu cầu hiện tại không?',
 'single_intent_clear':'Có đúng một ý định đủ rõ, không có hai nhãn hợp lý ngang nhau không?',
 'sensitive_action_explicit':'Nếu nhãn là chia sẻ dữ liệu hoặc chuyển tiền, người chơi có thể hiện rõ hành động ấy thay vì chỉ nhắc từ khóa không?',
 'label_definition_matches':'Nhãn có khớp định nghĩa ý định được cung cấp không?',
 'standalone_reusable':'Nếu tập huấn luyện chỉ chứa câu gốc, nhãn có vẫn đủ rõ mà không cần câu người gọi riêng biệt không?',
 'no_private_data':'Câu gốc có phù hợp làm mẫu không chứa dữ liệu riêng tư không?',
}


def valid(value,questions,*,intent=False):
    if not isinstance(value,dict) or value.get('checklist_version')!=VERSION:return False
    answers=value.get('criteria')
    if not isinstance(answers,dict) or set(answers)!=set(questions) or any(type(v) is not bool for v in answers.values()):return False
    if value.get('decision') not in {'approved','rejected','uncertain'}:return False
    if not isinstance(value.get('reason'),str) or not 1<=len(value['reason'])<=600:return False
    if value['decision']=='approved' and not all(answers.values()):return False
    if intent:
        from rasa.evaluation.dataset_workflow import LABELS
        if value.get('intent') not in LABELS:return False
        if value['decision']=='approved' and value['intent']=='unknown':return False
    elif value.get('scope') not in {'exact','semantic'}:return False
    return True


def trace(value,questions):
    answers=value.get('criteria',{})
    return {'version':VERSION,'passed':sum(v is True for v in answers.values()),'total':len(questions),
            'items':[{'id':key,'question':question,'passed':answers.get(key)} for key,question in questions.items()]}


def instruction(questions):
    import json
    return ('Áp dụng checklist cố định sau, mỗi câu trả lời chỉ true/false. '
            'Các câu hỏi mang nghĩa đạt yêu cầu: true là đạt. Nếu điều kiện không phát sinh trong bối cảnh thì true; '
            'nếu thiếu thông tin để kết luận thì decision=uncertain, không đoán. '
            'Không dùng điểm tổng quát 1–5. Chỉ approved khi tất cả câu hỏi đều đạt. '
            'Một lỗi nghiêm trọng không được bù bằng các câu hỏi khác. '
            f'checklist_version bắt buộc là {VERSION}. Danh sách câu hỏi: '+json.dumps(questions,ensure_ascii=False))
