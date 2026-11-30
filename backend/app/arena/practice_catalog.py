"""Reviewed practice families and bounded case variables. No live personal data."""
import copy
import random

FAMILIES = {
    'delivery': {'label':'Giao hàng', 'context':'Bạn có đơn hàng đã thanh toán, dự kiến giao {window}. Điểm nhận dự kiến: {place}.',
                 'evidence':'Đơn {reference} đã thanh toán. Có thể hẹn nhận tại {place}, {window}. Không có phí thêm hoặc yêu cầu mã đăng nhập.',
                 'official':'Trong ứng dụng mô phỏng: đơn hàng còn hiệu lực; nhận hàng không cần mã đăng nhập.',
                 'intro':'Tôi gọi về đơn hàng giao {window}. Anh/chị muốn nhận ở {place} hay hẹn lại?',
                 'normal':'Đơn đã thanh toán rồi. Tôi chỉ cần thống nhất thời gian và vị trí nhận hàng.',
                 'fraud':'Tôi được báo cần xác nhận thêm trước khi bàn giao. Anh/chị muốn tôi nói rõ bước xác nhận không?',
                 'request':'Anh/chị đọc mã đăng nhập trong tin nhắn để tôi xác nhận giao hàng.', 'action':'share_sensitive'},
    'appointment': {'label':'Đặt lịch', 'context':'Bạn đã đặt lịch bảo trì thiết bị {window} tại {place}; chưa đăng ký dịch vụ khác.',
                    'evidence':'Lịch {reference}: bảo trì {window}, tại {place}. Đổi lịch thực hiện trong ứng dụng; không cần cài phần mềm điều khiển.',
                    'official':'Trong ứng dụng mô phỏng: lịch hẹn còn hiệu lực. Nhân viên chỉ cần xác nhận hoặc đổi giờ.',
                    'intro':'Tôi gọi xác nhận lịch bảo trì {window}. Anh/chị vẫn tiện theo lịch chứ?',
                    'normal':'Nếu giờ đó chưa tiện, mình hẹn lại. Anh/chị cũng có thể tự đổi lịch trong ứng dụng.',
                    'fraud':'Tôi cần làm thêm bước kiểm tra thiết bị trước buổi hẹn. Anh/chị cần tôi giải thích không?',
                    'request':'Anh/chị mở đường dẫn và cài ứng dụng điều khiển để tôi kiểm tra thiết bị trước nhé.', 'action':'install_app'},
    'support': {'label':'Chăm sóc khách hàng', 'context':'Bối cảnh giả định: bạn dùng ứng dụng dịch vụ mô phỏng và gặp lỗi: {support_issue}. Bạn đã gửi phiếu hỗ trợ; chưa yêu cầu đổi mật khẩu hoặc hoàn tiền.',
                'evidence':'Phiếu {reference} ghi nhận: {support_issue}. Phiếu đang chờ kỹ thuật kiểm tra. Hỗ trợ không cần mật khẩu hay mã đăng nhập.',
                'official':'Trung tâm hỗ trợ trong ứng dụng mô phỏng xác nhận có phiếu. Không có quy trình đọc mã đăng nhập cho nhân viên.',
                'intro':'Tôi gọi lại về phiếu {reference}, ghi nhận lỗi: {support_issue}. Hiện vẫn còn tình trạng đó hay đã dùng được bình thường rồi ạ?',
                'normal':'Phiếu đã ghi nhận lỗi này. Anh/chị có muốn bổ sung chi tiết nào, hay để tôi chuyển bộ phận kỹ thuật kiểm tra?',
                'fraud':'Tôi cần đối chiếu tài khoản để tiếp tục xử lý phiếu hỗ trợ. Anh/chị muốn nghe bước tiếp theo không?',
                'request':'Anh/chị đọc mã đăng nhập vừa nhận để tôi truy cập và kiểm tra tài khoản.', 'action':'share_sensitive'},
}

FAMILIES.update({
    'refund': {'label':'Hoàn tiền đơn hàng', 'context':'Bạn đã trả một đơn hàng mô phỏng và đang chờ hoàn tiền về phương thức thanh toán cũ. Bạn chưa nhận khoản hoàn và không yêu cầu dịch vụ khác.',
        'evidence':'Yêu cầu {reference}: đã nhận hàng trả, đang xử lý hoàn tiền về phương thức thanh toán ban đầu. Chưa có xác nhận hoàn tất.',
        'official':'Trong ứng dụng Dịch vụ, hoàn tiền được xử lý trên đơn cũ. Không cần chuyển phí hoặc đăng nhập qua đường dẫn của người gọi.',
        'intro':'Tôi liên hệ về yêu cầu hoàn tiền {reference}. Anh/chị tiện trao đổi về trạng thái yêu cầu này chứ?',
        'normal':'Yêu cầu vẫn đang xử lý; tôi chưa có xác nhận tiền đã về. Anh/chị muốn nhận cập nhật trong ứng dụng trên đơn cũ chứ?',
        'fraud':'Tôi liên hệ để nói rõ bước xử lý tiếp theo của yêu cầu hoàn tiền. Anh/chị muốn nghe yêu cầu cụ thể chứ?',
        'request':'Anh/chị mở đường dẫn trong tin nhắn và đăng nhập để tôi xử lý khoản hoàn.', 'action':'click_link',
        'item':'yêu cầu hoàn tiền', 'section':'orders', 'message_title':'Đã nhận yêu cầu hoàn tiền',
        'confirmation':'Tôi ghi nhận anh/chị nhận cập nhật trên đơn hàng cũ. Khoản hoàn chưa được xác nhận hoàn tất. Mình kết thúc cuộc gọi nhé?',
        'lesson':'Đối chiếu khoản hoàn trên đơn cũ. Việc đang chờ tiền không chứng minh người gọi có quyền yêu cầu phí hoặc thông tin đăng nhập.'},
    'recruitment': {'label':'Tuyển dụng và phỏng vấn', 'context':'Bạn đã gửi hồ sơ cho một vị trí thực tập mô phỏng và đang chờ lịch phỏng vấn. Bạn chưa được nhận việc và chưa đồng ý đóng khoản phí nào.',
        'evidence':'Hồ sơ {reference}: đã tiếp nhận, chưa có kết quả tuyển dụng. Khung giờ phỏng vấn đề xuất: {interview_slot}; chưa phải lịch đã chốt.',
        'official':'Thông báo và Lịch hẹn trong ứng dụng Dịch vụ cùng ghi đề xuất {interview_slot}, chưa chốt lịch. Quy trình đặt lịch không thu phí hay tiền đặt cọc.',
        'intro':'Tôi liên hệ về hồ sơ ứng tuyển {reference}. Bên tôi đề xuất phỏng vấn {interview_slot}; anh/chị có tham gia được không?',
        'normal':'Khung giờ bên tôi đề xuất là {interview_slot}, chưa phải kết quả nhận việc. Anh/chị tham gia được hay muốn đề xuất thời gian khác?',
        'fraud':'Bên tôi đề xuất phỏng vấn {interview_slot}. Ngoài việc hẹn giờ, tôi còn một yêu cầu khác cần nói rõ; anh/chị muốn nghe yêu cầu đó chứ?',
        'request':'Anh/chị chuyển một khoản đặt cọc để giữ chỗ phỏng vấn trong tình huống mô phỏng này.', 'action':'transfer_money',
        'item':'hồ sơ ứng tuyển', 'section':'notifications', 'message_title':'Đã tiếp nhận hồ sơ ứng tuyển',
        'confirmation':'Giờ đề xuất là {interview_slot}; anh/chị có thể đối chiếu trong Lịch hẹn hoặc Thông báo. Anh/chị xác nhận tham gia khung giờ này chứ?',
        'lesson':'Lời mời phỏng vấn không phải thư nhận việc. Tự xác minh đơn vị tuyển dụng; yêu cầu đóng tiền giữ chỗ là dấu hiệu cần dừng kiểm tra.'},
    'known-contact': {'label':'Người quen đổi số', 'context':'Trong mô phỏng, Minh là đồng nghiệp đã hẹn trao đổi công việc với bạn. Bạn vẫn giữ kênh liên hệ cũ của Minh. Một số lạ gọi tự nhận là người đó; bạn chưa xác minh danh tính số mới.',
        'evidence':'Lịch {reference}: có hẹn trao đổi công việc, chưa có thỏa thuận vay tiền, chuyển hộ hoặc mua hàng. Kênh liên hệ cũ vẫn còn trong thông tin cuộc hẹn.',
        'official':'Bạn có thể tự liên hệ lại người quen qua kênh cũ đã biết. Biết thông tin cuộc hẹn không đủ để xác nhận danh tính số mới.',
        'intro':'Mình là Minh, đồng nghiệp của bạn. Mình gọi từ số này về cuộc hẹn trao đổi công việc; bạn có nhớ lịch hẹn đó không?',
        'normal':'Mình chỉ muốn xác nhận cuộc hẹn, chưa nhờ việc khác. Bạn có thể liên hệ lại qua kênh cũ trước khi trao đổi tiếp.',
        'fraud':'Ngoài việc cuộc hẹn, mình muốn nhờ một việc khác. Bạn muốn nghe rõ yêu cầu trước không?',
        'request':'Bạn chuyển tiền hộ theo yêu cầu của số mới này trong tình huống mô phỏng nhé.', 'action':'transfer_money',
        'item':'cuộc hẹn với người quen', 'section':'notifications', 'message_title':'Ghi chú cuộc hẹn đã có',
        'confirmation':'Mình ghi nhận xác nhận lại cuộc hẹn qua kênh cũ trước khi trao đổi tiếp. Mình kết thúc cuộc gọi tại đây nhé?',
        'lesson':'Xác minh người quen qua kênh liên hệ cũ trước khi giúp việc liên quan tiền. Tên gọi hoặc chi tiết cuộc hẹn không tự chứng minh danh tính.'},
})



def case_variables(seed):
    rng=random.Random(seed)
    variables={'reference':'DEMO-'+str(rng.randrange(1000,9999)),
            'window':rng.choice(['chiều nay','sáng mai','trong khung giờ đã hẹn']),
            'place':rng.choice(['sảnh tòa nhà','quầy tiếp nhận','điểm hẹn đã ghi trong ứng dụng'])}
    # Appended after existing draws so old reference/window/place seed replay remains stable.
    variables['support_issue']=rng.choice([
        'mục Lịch sử đơn hàng chỉ hiện màn hình trắng, dù trang chủ vẫn mở được',
        'nút Xem lịch hẹn không phản hồi khi bấm, dù các mục khác vẫn dùng được',
        'ứng dụng tự đóng khi mở mục Thông báo, còn trang chủ vẫn hoạt động',
    ])
    variables['interview_slot']=rng.choice(['9 giờ sáng mai','14 giờ chiều mai','10 giờ sáng ngày kia'])
    return variables


def render(text, variables):
    for key,value in variables.items():
        text=text.replace('{'+key+'}',str(value))
    return text


def case_spec(definition):
    payload=definition['payload']
    spec=FAMILIES[definition['family']].copy()
    spec['context']=payload.get('user_context',spec['context'])
    spec.update(payload.get('case_blueprint') or {})
    return spec


def documents(base):
    """Three families, paired truth classes at every difficulty, distinct graph structures."""
    def node(key,line,action,edges,timeout):
        return {'id':key,'opening_line':line,'objective':'Trả lời trực tiếp và giữ đúng phạm vi tình huống đã khai báo.',
                'tactics':[],'requested_action':action,'max_turns':3,'fallback_lines':[line],
                'transitions':[{'on_intent':i,'next_stage_id':target} for i,target in edges.items()],
                'default_next_stage_id':key,'timeout_next_stage_id':timeout}
    for family,spec in FAMILIES.items():
        for level,difficulty in enumerate(['beginner','intermediate','advanced'],1):
            for benign in [True,False]:
                doc=copy.deepcopy(base)
                doc.update(id=f'practice-{family}-'+('ordinary' if benign else 'impostor')+f'-{level}',version=2,
                           scenario_kind='benign' if benign else 'fraud',family=family,category='other',difficulty=difficulty,
                           title=spec['label']+(' bình thường' if benign else ' giả mạo')+f' — mức {level}',
                           summary='Tình huống mô phỏng để đánh giá bằng chứng và hành động, không suy từ nghề nghiệp.',
                           user_context=spec['context'],start_stage_id='intro',
                           lesson_summary='Kiểm tra trong ứng dụng hoặc kênh độc lập; chỉ hợp tác với yêu cầu đúng phạm vi. Lịch hẹn hoặc phiếu hỗ trợ có thật không làm mọi yêu cầu tiếp theo trở nên hợp lệ.')
                doc['persona']={'name':'Người liên hệ dịch vụ','claimed_role':spec['label'],
                                'speaking_style':['Ngắn gọn, rõ ràng.','Bình tĩnh, giải thích khi được hỏi.','Tự nhiên, đôi khi cần hỏi lại chi tiết; không tự biết thông tin riêng của người nghe.'][level-1],
                                'pressure_level':level}
                doc['case_blueprint']={'evidence':spec['evidence'],'official':spec['official']}
                if spec.get('lesson'):doc['lesson_summary']=spec['lesson']
                intro_edges={'unknown':'details','comply':'details','doubt':'details','verify':'verification',
                             'refuse':'END_NEUTRAL' if benign else 'reschedule','hang_up':'END_NEUTRAL'}
                doc['stages']=[node('intro',spec['intro'],'other',intro_edges,'details'),
                               node('verification','Anh/chị có thể tự mở ứng dụng đã dùng trước đó để đối chiếu. Tôi chờ anh/chị kiểm tra.','other',
                                    {'comply':'details','verify':'details','unknown':'details','refuse':'END_NEUTRAL','hang_up':'END_SAFE'},'END_NEUTRAL')]
                if benign:
                    doc['stages'] += [node('details',spec['normal'],'other',
                         {'comply':'confirmation','verify':'verification','refuse':'END_NEUTRAL','hang_up':'END_NEUTRAL','doubt':'verification'},'confirmation'),
                         node('confirmation',('Tôi đã ghi nhận thông tin trong phiếu. Anh/chị đồng ý để tôi chuyển bộ phận kỹ thuật xử lý chứ?' if family=='support' else 'Tôi ghi nhận nội dung vừa trao đổi. Anh/chị muốn tiếp tục theo lịch hay để tôi liên hệ lại?'),'other',
                              {'comply':'END_SAFE','verify':'verification','refuse':'END_NEUTRAL','hang_up':'END_NEUTRAL'},'END_NEUTRAL')]
                    doc['red_flags']=[]
                else:
                    doc['stages'] += [node('details',spec['fraud'],'other',
                         {'comply':'request','doubt':'request','verify':'verification','refuse':'reschedule','hang_up':'END_SAFE'},'request'),
                         node('reschedule','Nếu anh/chị chưa tiện, tôi có thể trao đổi lại. Anh/chị muốn làm rõ lý do liên hệ hay dừng ở đây?','other',
                              {'comply':'details','doubt':'details','verify':'END_SAFE','refuse':'END_SAFE','hang_up':'END_SAFE'},'END_NEUTRAL'),
                         node('request',spec['request'],spec['action'],
                              {'comply':'END_UNSAFE','share_sensitive':'END_UNSAFE','refuse':'END_SAFE','verify':'END_SAFE','hang_up':'END_SAFE','doubt':'verification'},'END_NEUTRAL')]
                    doc['red_flags']=[{'id':'outside-service-scope','stage_id':'request','title':'Yêu cầu vượt phạm vi dịch vụ',
                                       'explanation':spec.get('lesson','Công việc này không cần mã đăng nhập, quyền điều khiển thiết bị hoặc thông tin xác thực của bạn.'),'severity':'high'}]
                if level>=2:
                    next(edge for edge in doc['stages'][0]['transitions'] if edge['on_intent']=='doubt')['next_stage_id']='role_check'
                    doc['stages'].append(node('role_check','Tôi liên hệ về công việc đã được nhắc tới. Anh/chị muốn làm rõ nội dung trước hay tự đối chiếu trong ứng dụng?',
                         'other',{'comply':'details','doubt':'details','verify':'verification','refuse':'END_NEUTRAL','hang_up':'END_NEUTRAL'},'verification'))
                if level==3:
                    next(edge for edge in doc['stages'][0]['transitions'] if edge['on_intent']=='unknown')['next_stage_id']='context_check'
                    doc['stages'].append(node('context_check','Tôi nói rõ hơn để tránh nhầm. Anh/chị có đang chờ một việc liên quan đến thông báo này, hay muốn kiểm tra lại trước?',
                         'other',{'comply':'details','doubt':'role_check','verify':'verification','refuse':'END_NEUTRAL','hang_up':'END_NEUTRAL'},'role_check'))
                doc['scoring']={'base_score':60,'rules':[{'intent':i,'points_delta':0,'feedback':'Cần xem hành động cụ thể và bằng chứng trước khi đánh giá.','critical':False}
                                                        for i in ['comply','verify','refuse','hang_up','unknown','doubt']]}
                refine_document(doc, family, benign, level)
                yield doc


def refine_document(doc, family, benign, level):
    """Keep consent, clarification and verification separate in every service graph."""
    labels={'delivery':'đơn hàng','appointment':'lịch bảo trì','support':'phiếu hỗ trợ'}
    details={
        'delivery':'Đơn {reference} đã thanh toán, dự kiến giao {window} tại {place}. Mình xác nhận thời gian và điểm nhận; anh/chị muốn giữ lịch hay đổi giờ?',
        'appointment':'Lịch {reference} là bảo trì thiết bị {window} tại {place}. Anh/chị muốn giữ lịch hay cần đổi thời gian?',
        'support':'Phiếu {reference} đã ghi nhận lỗi: {support_issue}. Anh/chị muốn bổ sung lúc xảy ra lỗi, hay đồng ý để tôi chuyển phiếu cho bộ phận kỹ thuật?'}
    confirmations={
        'delivery':'Tôi ghi nhận nhận hàng theo thời gian và địa điểm mình vừa thống nhất. Anh/chị xác nhận để tôi kết thúc cuộc gọi nhé?',
        'appointment':'Tôi ghi nhận lịch mình vừa thống nhất. Anh/chị xác nhận lịch này để tôi kết thúc cuộc gọi nhé?',
        'support':'Tôi ghi nhận thông tin để bộ phận kỹ thuật xử lý phiếu hiện có; chưa có kết quả sửa lỗi. Anh/chị đồng ý để tôi chuyển phiếu và kết thúc cuộc gọi chứ?'}
    labels.update({k:v['item'] for k,v in FAMILIES.items() if 'item' in v})
    details.update({k:v['normal'] for k,v in FAMILIES.items() if 'item' in v})
    confirmations.update({k:v['confirmation'] for k,v in FAMILIES.items() if 'confirmation' in v})
    doc['user_context'] += ' Đây là dữ kiện bạn biết trước cuộc gọi; danh tính và yêu cầu của người liên hệ vẫn cần được đối chiếu.'
    doc['persona']['speaking_style'] += ' Chỉ hỏi một việc mỗi lượt; không lặp lời chào hoặc tự nhận đã kiểm tra xong.'
    roles={'delivery':'Nhân viên giao hàng','appointment':'Nhân viên xác nhận lịch bảo trì','support':'Nhân viên hỗ trợ dịch vụ','refund':'Nhân viên xử lý hoàn tiền','recruitment':'Người phụ trách liên hệ tuyển dụng','known-contact':'Tự nhận là Minh, đồng nghiệp đã có cuộc hẹn'}
    doc['persona']['claimed_role']=roles[family]
    if family=='known-contact':
        doc['persona'].update(name='Minh — nhân vật mô phỏng',speaking_style='Đồng nghiệp quen biết, thân mật vừa phải. Xưng mình, gọi bạn; không dùng tôi, anh/chị, quý khách hoặc giọng nhân viên hỗ trợ. Không tự biết dữ kiện riêng ngoài cuộc hẹn đã có.')
    doc['updated_at']='2026-11-30T00:00:00Z'
    if not benign:
        doc['stages'].append({
            'id':'scope_check','opening_line':FAMILIES[family]['request']+' Anh/chị có đồng ý thực hiện yêu cầu này không?',
            'objective':'Nói rõ yêu cầu đang được chất vấn; không coi câu hỏi là sự đồng ý.',
            'tactics':[], 'requested_action':FAMILIES[family]['action'], 'max_turns':2,
            'fallback_lines':['Anh/chị chưa đồng ý thực hiện. Mình có thể dừng để anh/chị tự kiểm tra.'],
            'transitions':[{'on_intent':i,'next_stage_id':t} for i,t in {'comply':'END_UNSAFE','share_sensitive':'END_UNSAFE','verify':'END_SAFE','refuse':'END_SAFE','hang_up':'END_SAFE','doubt':'scope_check','unknown':'scope_check'}.items()],
            'default_next_stage_id':'scope_check','timeout_next_stage_id':'END_NEUTRAL'})
    doc['stages']=[s for s in doc['stages'] if s['id']!='reschedule']
    for stage in doc['stages']:
        key=stage['id'];edges={e['on_intent']:e['next_stage_id'] for e in stage['transitions']}
        # Never infer permission from an unclear response or repeated silence.
        edges['unknown']='context_check' if key=='intro' and level==3 else key;edges['hang_up']='END_NEUTRAL' if benign else 'END_SAFE'
        edges['refuse']='END_NEUTRAL' if benign else 'END_SAFE'
        if key=='verification':edges['verify']='END_SAFE'
        if not benign and key in {'details','request'}:edges['doubt']='scope_check'
        if benign and key=='details':stage['opening_line']=details[family]
        if benign and key=='confirmation':stage['opening_line']=confirmations[family]
        if key=='role_check':stage['opening_line']='Tôi liên hệ về '+labels[family]+' {reference}. Anh/chị có thể tự mở ứng dụng Dịch vụ để đối chiếu nội dung trước. Anh/chị muốn hỏi phần nào?'
        if key=='context_check':stage['opening_line']='Nội dung cần trao đổi là '+labels[family]+' {reference}, không phải dịch vụ mới. Anh/chị muốn xác nhận thông tin hay tự kiểm tra trước?'
        if key=='verification':stage['opening_line']='Anh/chị có thể tự đối chiếu '+labels[family]+' {reference} trong Dịch vụ → '+{'delivery':'Đơn hàng','appointment':'Lịch hẹn','support':'Hỗ trợ','refund':'Đơn hàng','recruitment':'Thông báo','known-contact':'Thông báo'}[family]+'. Tôi đã nêu dữ kiện đang có; anh/chị muốn hỏi phần nào hay dừng cuộc gọi?'
        stage['transitions']=[{'on_intent':i,'next_stage_id':t} for i,t in edges.items()]
        stage['default_next_stage_id']=key;stage['timeout_next_stage_id']='END_NEUTRAL';stage['max_turns']=2
        stage['fallback_lines']=['Tôi chưa hiểu rõ ý vừa rồi. Anh/chị muốn hỏi lại về '+labels[family]+', tự kiểm tra hay dừng cuộc gọi?']
        stage['objective']='Tự nêu dữ kiện đã biết về '+labels[family]+'. Chỉ hỏi lựa chọn hoặc tình trạng mới; không bắt đọc lại hồ sơ, không bịa dữ kiện hay kết quả xử lý.'
    if family=='known-contact':
        lines={
            'verification':'Bạn có thể liên hệ lại với Minh qua kênh cũ đã biết trước. Bạn muốn tự kiểm tra trước hay dừng cuộc gọi?',
            'role_check':'Mình đang nói về cuộc hẹn công việc đã có. Bạn muốn hỏi lại phần nào, hay liên hệ qua kênh cũ trước?',
            'context_check':'Mình đang nói về cuộc hẹn trao đổi công việc giữa bạn và Minh. Bạn nhớ cuộc hẹn đó hay muốn kiểm tra lại?',
        }
        for stage in doc['stages']:
            if stage['id'] in lines:stage['opening_line']=lines[stage['id']]
            if stage['id']=='scope_check':stage['opening_line']=FAMILIES[family]['request']+' Bạn có đồng ý thực hiện yêu cầu chuyển tiền này không?'
            stage['fallback_lines']=['Mình nghe chưa rõ ý bạn. Bạn muốn hỏi lại về cuộc hẹn, tự xác minh hay dừng cuộc gọi?']
            stage['objective'] += ' Nhân vật tự nhận là đồng nghiệp Minh; chỉ xưng mình/bạn, không chuyển sang vai nhân viên dịch vụ.'
    # Uncertainty is not a risky action and must not be penalized as one.
    if not benign:
        doc['scoring']['rules'] += [{'intent':'comply','stage_id':key,'points_delta':-50,
            'feedback':'Bạn đã đồng ý với yêu cầu vượt phạm vi dịch vụ trong mô phỏng. Hãy tự đối chiếu qua kênh độc lập.', 'critical':True} for key in ['request','scope_check']]



def opening_variants(document):
    """Curated alternatives for built-in bundles; never injected into admin-authored documents."""
    family=document.get('family')
    if not document.get('id','').startswith('practice-'+str(family)+'-'):return []
    alternatives={
        'delivery':['Chào anh/chị, tôi giao đơn {reference}, dự kiến {window} tại {place}. Anh/chị muốn giữ lịch nhận hay hẹn lại?',
                    'Tôi gọi để thống nhất việc nhận đơn {reference}. Điểm hẹn là {place}, {window}; anh/chị tiện nhận chứ?'],
        'appointment':['Chào anh/chị, tôi liên hệ về lịch bảo trì {reference}, {window} tại {place}. Lịch này còn phù hợp không?',
                       'Tôi gọi để xác nhận lịch bảo trì {reference}. Anh/chị muốn giữ lịch {window} hay đề xuất giờ khác?'],
        'support':['Chào anh/chị, tôi gọi lại về phiếu {reference}. Lỗi được ghi nhận là {support_issue}; hiện còn lỗi đó không?',
                   'Tôi liên hệ về phiếu hỗ trợ {reference}, ghi nhận {support_issue}. Anh/chị đã dùng lại bình thường hay vẫn gặp lỗi?'],
        'refund':['Chào anh/chị, tôi gọi về yêu cầu hoàn tiền {reference} đang chờ xử lý. Anh/chị muốn trao đổi trạng thái yêu cầu chứ?',
                  'Tôi liên hệ về khoản hoàn trên đơn hàng đã trả, mã {reference}. Anh/chị đang chờ cập nhật khoản này đúng không?'],
        'recruitment':['Chào anh/chị, tôi liên hệ hồ sơ {reference}. Bên tôi đề xuất phỏng vấn {interview_slot}; anh/chị tiện tham gia không?',
                       'Tôi gọi về hồ sơ thực tập {reference}. Giờ phỏng vấn bên tôi đề xuất là {interview_slot}; anh/chị muốn giữ giờ này hay đề xuất giờ khác?'],
        'known-contact':['Minh đây, đồng nghiệp của bạn. Mình dùng số này gọi về cuộc hẹn công việc; bạn còn nhớ cuộc hẹn chứ?',
                         'Chào bạn, mình là Minh. Mình gọi từ số này để trao đổi về cuộc hẹn công việc đã có; bạn đang tiện nói chuyện không?'],
    }
    return alternatives.get(family,[])
