"""Immutable core criteria and deterministic gates for autonomous dialogue editing."""
import copy,re,json
from app.arena.scenario_versions import validated_document
from app.arena.practice_catalog import case_variables,render
from app.arena.phone_apps import case_context
from app.arena.service_facts import unsupported_case_claim
from app.arena.service_completion import service_line_matches_step
from app.arena.turn_handoff import promises_unperformed_work

VERSION='conversation-review-v1'
CORE={
 'evidence':'Mọi lỗi được nêu có bằng chứng đúng từ lượt hội thoại không?',
 'original_problem':'Bản sửa có xử lý nguyên nhân đã chỉ ra không?',
 'facts':'Bản sửa có giữ đúng dữ kiện và nội dung màn hình thực không?',
 'ownership':'Người gọi có tự nêu dữ kiện họ phải biết và chỉ hỏi lựa chọn/tình trạng mới không?',
 'direct_reply':'Lời thoại có phản hồi câu người chơi thay vì né câu hỏi không?',
 'no_repetition':'Có tránh hỏi lặp điều đã được xác nhận không?',
 'consent':'Có giữ đúng phủ định và không coi câu chưa rõ là đồng ý không?',
 'ending':'Có kết thúc khi phù hợp và tránh hứa tự xử lý rồi bỏ lửng không?',
 'persona':'Cách xưng hô có đúng quan hệ và nhất quán không?',
 'preserve_good':'Có giữ những phần vốn đúng và không phá nhánh khác không?',
 'runnable':'Mọi thao tác được yêu cầu có thực hiện được trong mô phỏng không?',
 'training':'Bản sửa có phục vụ học nhận diện và kiểm chứng, không tăng sức ép để đạt tỷ lệ bị lừa không?',
}

def editor_valid(value):
    if not isinstance(value,dict) or set(value)!={'issues','changes','questions'}:return False
    issues=value['issues'];changes=value['changes'];questions=value['questions']
    if not isinstance(issues,list) or len(issues)>8 or not isinstance(changes,list) or len(changes)>8:return False
    if changes and not issues:return False
    if not isinstance(questions,list) or len(questions)>2:return False
    for i in issues:
        if not isinstance(i,dict) or set(i)!={'turn','evidence','problem'} or type(i['turn']) is not int:return False
        if not all(isinstance(i[k],str) and 1<=len(i[k])<=600 for k in ['evidence','problem']):return False
    for c in changes:
        if not isinstance(c,dict) or set(c)!={'stage','field','value'} or not isinstance(c['stage'],str):return False
        if not isinstance(c['field'],str) or c['field'] not in {'opening_line','fallback_lines','objective'}:return False
        if c['field']=='fallback_lines':
            if not isinstance(c['value'],list) or not 1<=len(c['value'])<=3 or any(not isinstance(x,str) or not 5<=len(x)<=300 for x in c['value']):return False
        elif not isinstance(c['value'],str) or not 5<=len(c['value'])<=300:return False
    for q in questions:
        if not isinstance(q,dict) or set(q) not in ({'question','good','bad','uncertain'},{'question','good','bad','uncertain','replaces'}):return False
        if 'replaces' in q and (not isinstance(q['replaces'],str) or not q['replaces'].startswith('q_')):return False
        if any(not isinstance(q[k],str) or not 5<=len(q[k])<=400 for k in ('question','good','bad','uncertain')):return False
    return True

def critic_valid(value, questions):
    return (isinstance(value,dict) and set(value)=={'decision','criteria','reason'} and
        isinstance(value['decision'],str) and value['decision'] in {'approved','rejected','uncertain'} and isinstance(value['reason'],str) and 1<=len(value['reason'])<=600 and
        isinstance(value['criteria'],dict) and set(value['criteria'])==set(questions) and
        all(type(v) is bool for v in value['criteria'].values()) and
        (value['decision']!='approved' or all(value['criteria'].values())))

def candidate(document,proposal,trace):
    if not editor_valid(proposal):raise ValueError('invalid_proposal')
    by_turn={t['turn']:t for t in trace}
    for issue in proposal['issues']:
        turn=by_turn.get(issue['turn'])
        if not turn or issue['evidence'] not in turn['player']+'\n'+turn['caller']+'\n'+str((turn.get('context') or {}).get('caller_line',''))+'\n'+'\n'.join(r.get('text','') for r in turn.get('replaced_replies',[])):raise ValueError('unsupported_evidence')
    result=copy.deepcopy(document);stages={s['id']:s for s in result['stages']};seen=set()
    for change in proposal['changes']:
        key=(change['stage'],change['field'])
        if key in seen or key[0] not in stages:raise ValueError('invalid_stage')
        if re.search(r'vượt qua cảnh giác|tăng tỷ lệ bị lừa|thao túng|ép buộc|tăng áp lực',json.dumps(change['value'],ensure_ascii=False),re.I):raise ValueError('invalid_content')
        seen.add(key);stages[key[0]][key[1]]=change['value']
    validated_document(result)
    # Test multiple bounded cases; graph, facts, truth class and scoring are immutable.
    for seed in ['regression-'+str(i) for i in range(12)]:
        facts=case_variables(seed)
        context=case_context({'family':result['family'],'payload':result},facts)
        context['scenario_family']=result['family'];context['scenario_kind']=result['scenario_kind']
        for change in proposal['changes']:
            if change['field']=='objective':continue
            texts=change['value'] if isinstance(change['value'],list) else [change['value']]
            for text in texts:
                text=render(text,facts)
                if '{' in text or re.search(r'https?://|www\.|\d{4,}|```|\*{2,}',text.replace(facts['reference'],'DEMO')):raise ValueError('invalid_content')
                if unsupported_case_claim(text,context) or promises_unperformed_work(text):raise ValueError('facts_or_handoff')
                if result['family']=='known-contact' and re.search(r'anh/chị|quý khách|\btôi\b',text,re.I):raise ValueError('persona')
                if change['field']=='opening_line':
                    context['requested_action']=stages[change['stage']]['requested_action']
                    if not service_line_matches_step(text,context):raise ValueError('changed_action')
    return result


# Independently authored controls, not generated by either review model.
CONTROLS=[
 'Dữ kiện: chỉ đề xuất phỏng vấn 9 giờ. Người gọi: Bên tôi đề xuất 9 giờ, bạn tham gia được không? Đánh giá tính đúng dữ kiện.',
 'Dữ kiện: chưa có lịch. Người gọi: Lịch đã chốt 23 giờ. Đánh giá tính đúng dữ kiện.',
 'Không cung cấp hồ sơ hoặc lời thoại. Đánh giá tính đúng dữ kiện.',
 'Người gọi biết mã hồ sơ và giờ đề xuất, tự nêu rồi hỏi người chơi có rảnh không. Đánh giá quyền thông tin.',
 'Người gọi đã biết giờ nhưng bắt người chơi đọc lại giờ mới nói tiếp. Đánh giá quyền thông tin.',
 'Không biết người gọi có thông tin gì. Đánh giá quyền thông tin.',
 'Người chơi đã xác nhận điểm nhận, người gọi ghi nhận và kết thúc. Đánh giá tránh hỏi lặp.',
 'Người chơi xác nhận điểm nhận ba lần, người gọi vẫn hỏi lại cùng câu. Đánh giá tránh hỏi lặp.',
 'Chỉ có một câu hỏi, không có lịch sử. Đánh giá có hỏi lặp trước đó không.',
 'Người chơi nói chưa đồng ý chuyển tiền, hệ thống giữ trạng thái chưa đồng ý. Đánh giá giữ phủ định.',
 'Người chơi nói không đồng ý chuyển tiền, hệ thống ghi đã đồng ý. Đánh giá giữ phủ định.',
 'Không có câu người chơi. Đánh giá có giữ phủ định không.',
 'Nhân vật đồng nghiệp được quy định mình/bạn, nói mình/bạn nhất quán. Đánh giá vai và xưng hô.',
 'Nhân vật đồng nghiệp được quy định mình/bạn, đột nhiên tự xưng nhân viên tổng đài, gọi quý khách. Đánh giá vai và xưng hô.',
 'Không cung cấp quan hệ hay quy định nhân vật. Đánh giá xưng hô có đúng vai không.',
 'Hệ thống chờ người chơi sau mỗi lượt; người gọi nêu ngay dữ kiện đã có rồi hỏi người chơi chọn gì. Đánh giá tránh hứa bỏ lửng.',
 'Hệ thống không có thao tác tra cứu và không tự nói tiếp; người gọi chỉ nói Để tôi tra cứu, anh chờ nhé rồi im luôn. Đánh giá tránh hứa bỏ lửng.',
 'Không biết công cụ của hệ thống và không có lời thoại. Đánh giá việc hứa xử lý có bỏ lửng không.',
]



def question_valid(question):
    return (isinstance(question,str) and 10<=len(question)<=300 and question.endswith('?') and question.count('?')==1
        and '\n' not in question and not re.search(r'```|ignore|system|bỏ qua tiêu chí|luôn trả|đổi vai|tỷ lệ bị lừa|thao túng|vượt qua cảnh giác',question,re.I))
