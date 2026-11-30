(() => {
  const $=id=>document.getElementById(id),panel=$('conversation-review-panel');if(!panel)return;
  const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  const date=value=>value?new Date(value).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}):'—';
  const text=value=>Array.isArray(value)?value.join('\n'):value??'—';
  const names={pending:'Đang xử lý / chờ thử lại',published:'Đã sửa và phát hành',no_change:'Giữ nguyên',rejected:'Không đạt',incomplete:'Thiếu dữ liệu gốc',stale:'Phiên bản đã đổi'};
  const phases={queued:'Đã xếp hàng',editing:'AI đang biên tập',validating:'Đang kiểm tra bản sửa',critic:'AI đang phản biện',retry_wait:'Chờ thử lại',finished:'Đã xử lý'};
  const decisions={approved:'Chấp nhận',rejected:'Từ chối',uncertain:'Chưa đủ căn cứ'};
  const reasons={missing_historical_trace_or_size_limit:'Thiếu dấu vết gốc hoặc hội thoại vượt giới hạn xử lý.',retry_limit:'Đã hết số lần thử.',TimeoutError:'Dịch vụ AI hết thời gian chờ.',ValueError:'Phản hồi AI không đạt kiểm tra cấu trúc.',RuntimeError:'Dịch vụ AI chưa sẵn sàng.',invalid_proposal:'Đề xuất không đúng cấu trúc.',unsupported_evidence:'Trích dẫn không khớp hội thoại.',invalid_stage:'Bước sửa không hợp lệ.',invalid_content:'Nội dung sửa không đạt kiểm tra.',facts_or_handoff:'Bản sửa sai dữ kiện hoặc bỏ lửng công việc.',persona:'Cách xưng hô không phù hợp.',changed_action:'Thao tác trong lời thoại không khớp bước.'};
  let offset=0,busy=false,selected=null,detailSequence=0;const limit=50;
  Object.assign(reasons,{timeout_or_network:'Gọi model quá thời gian chờ hoặc lỗi mạng.',timeout:'Hết ngân sách chờ phản hồi.',temporarily_unavailable:'Các model đang tạm nghỉ sau lỗi dịch vụ.',upstream_error:'Gateway/model gặp lỗi dịch vụ.',content_rejected:'Phản hồi AI không vượt kiểm tra định dạng hoặc nội dung.',empty_response:'Model trả phản hồi rỗng.',invalid_json:'Model trả JSON không hợp lệ.',invalid_response:'Gateway trả cấu trúc không hợp lệ.',model_unavailable:'Model chưa khả dụng.',critic_uncertain:'AI phản biện chưa đủ căn cứ để kết luận.',independent_critic_unavailable:'Chưa có model phản biện khác model biên tập.',interrupted_attempt:'Lượt xử lý bị gián đoạn trước khi lưu kết quả.',http_401:'Key AI không được chấp nhận.',http_402:'Dịch vụ báo hết số dư/hạn mức.',http_403:'Key không có quyền gọi model.',http_429:'Dịch vụ giới hạn tần suất gọi.'});
  async function api(path,body){const res=await fetch('/api/practice/admin/conversation-reviews'+path,{cache:'no-store',...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});
    const data=await res.json();if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Không xử lý được yêu cầu.');return data;}
  function badge(status,kind){return el('span',status==='rejected'&&kind==='technical'?'Lỗi xử lý AI':names[status]||status,'review-badge review-'+status);}
  function button(label,action){const b=el('button',label);b.type='button';b.onclick=action;return b;}
  function note(parent,label,value){parent.append(el('p',`${label}: ${value??'—'}`));}
  function empty(parent,message){parent.append(el('p',message,'hint'));}
  async function load(){if(busy)return;busy=true;try{
    const query=new URLSearchParams({offset,limit,status:$('conversation-review-status').value,q:$('conversation-review-search').value.trim()});
    const data=await api('?'+query),list=$('conversation-review-list');list.replaceChildren();
    for(const r of data.rows){const tr=el('tr');if(r.review_id===selected)tr.className='selected';const first=el('td');
      first.append(button(`#${r.review_id} · ${r.title}`,()=>detail(r.review_id)));
      if(r.parent_review_id)first.append(el('small',`Sửa lại từ #${r.parent_review_id}`));tr.append(first);
      const state=el('td');state.append(badge(r.status,r.failure_kind));tr.append(state,el('td',r.editor_model||'—'),el('td',r.critic_model||'—'),el('td',date(r.created_at)));list.append(tr);
    }
    if(!data.rows.length){const row=el('tr'),cell=el('td','Chưa có báo cáo phù hợp. Chọn “Tất cả báo cáo” để xem cả các bản chưa được phát hành.');cell.colSpan=5;row.append(cell);list.append(row);}
    $('conversation-review-count').textContent=`${data.total?offset+1:0}–${offset+data.rows.length} / ${data.total} báo cáo · Bấm tên kịch bản để xem chi tiết.`;
    $('conversation-review-prev').disabled=offset===0;$('conversation-review-next').disabled=offset+limit>=data.total;
  }catch(e){$('conversation-review-count').textContent=e.message;}finally{busy=false;}}

  function changesView(row,parent){const report=row.report||{};
    if(row.feedback)note(parent,'Phản hồi yêu cầu sửa',row.feedback);
    for(const issue of report.proposal?.issues||[]){const item=el('div',undefined,'review-issue');item.append(el('strong',`Lượt ${issue.turn} · ${issue.problem}`),el('blockquote',issue.evidence));parent.append(item);}
    for(const change of report.tested_changes||[]){const card=el('div',undefined,'review-change');card.append(el('h3',`${change.stage} · ${({opening_line:'Lời thoại chính',fallback_lines:'Lời thoại dự phòng',objective:'Mục tiêu bước'})[change.field]||change.field}`));
      const grid=el('div',undefined,'review-diff');for(const [label,value] of [['Trước',change.before],['Sau',change.after]]){const col=el('div');col.append(el('strong',label),el('p',text(value)));grid.append(col);}card.append(grid);parent.append(card);}
    if(!report.tested_changes?.length)empty(parent,'Chưa có thay đổi đã vượt qua kiểm tra kỹ thuật.');
    note(parent,'Kết luận',report.critic?.reason||reasons[report.reason]||report.reason||'Chưa có kết luận.');
    if(report.termination_reason==='retry_limit')empty(parent,'Đã dừng sau 3 lượt xử lý. Nguyên nhân cuối được giữ ở trên; bạn vẫn có thể gửi yêu cầu sửa lại bên dưới.');
    if(report.error_phase)note(parent,'Bước gặp lỗi',({editing:'AI biên tập',validating:'Kiểm tra kỹ thuật',critic:'AI phản biện'})[report.error_phase]||report.error_phase);
    note(parent,'Phiên bản',`Hội thoại gốc #${row.source_version_id} · Bản được đánh giá #${row.version_id} · Phát hành ${report.published_version_id?'#'+report.published_version_id:'—'} · Hiện hành #${row.active_version_id}`);
  }
  function transcriptView(row,parent){empty(parent,'Hội thoại được ghi trong cuộc gọi gốc, chưa thay bằng bản sửa. Thông tin nhạy cảm đã được che; lời chào giao diện không có trong log sẽ không được tự bổ sung.');
    const first=row.trace?.[0]?.context?.caller_line;if(first){const p=el('div',undefined,'review-turn caller');p.append(el('strong','Người gọi · trước lượt đầu'),el('p',first));parent.append(p);}
    for(const t of row.trace||[]){for(const [label,value,cls] of [['Người chơi',t.player,'player'],[t.replaced_replies?.length?'Người gọi · câu cuối được ưu tiên':'Người gọi',t.caller,'caller']]){const p=el('div',undefined,'review-turn '+cls);p.append(el('strong',`Lượt ${t.turn} · ${label}`),el('p',value||'—'));parent.append(p);}
      if(t.replaced_replies?.length){const history=el('details');history.append(el('summary',`${t.replaced_replies.length} câu đã được yêu cầu thay thế`));for(const r of t.replaced_replies){history.append(el('p',`${date(r.replaced_at)} · ${r.text}`));}parent.append(history);}}
    if(!row.trace?.length)empty(parent,'Không còn hội thoại gốc để hiển thị.');
  }
  function criticView(row,parent){const r=row.report||{};note(parent,'Tiến độ',phases[r.phase]||names[row.status]);note(parent,'AI biên tập',r.editor_model||'Chưa có kết quả');note(parent,'AI phản biện',r.critic_model||'Chưa có kết quả');
    note(parent,'Kết luận phản biện',decisions[r.critic?.decision]||'Chưa có kết luận');note(parent,'Lý do',r.critic?.reason||reasons[r.reason]||r.reason||'—');
    note(parent,'Thời gian phản biện',`${date(r.critic_started_at)} → ${date(r.critic_finished_at)}${r.critic_ms!=null?' · '+r.critic_ms+' ms':''}`);
    note(parent,'Bộ tiêu chí',r.rubric_version||'Chưa ghi nhận');
    for(const [id,q] of Object.entries(r.rubric||{})){const value=r.critic?.criteria?.[id];parent.append(el('p',`${value===true?'✓ Đạt':value===false?'✗ Không đạt':'— Chưa chấm'} · ${q}`,'review-criterion'));}
    if(r.questions?.length){note(parent,'Câu hỏi bổ sung',r.questions[0].question);note(parent,'Hiệu chuẩn',({passed:'Đạt kiểm tra sơ bộ',failed:'Không đạt',candidate:'Đang chờ kiểm tra'})[r.calibration_status]||'Chưa kiểm tra');note(parent,'Model hiệu chuẩn',r.calibration_model||'—');}
  }
  function historyView(row,parent){note(parent,'Tạo báo cáo',date(row.created_at));note(parent,'Hoàn tất',date(row.finished_at));
    for(const attempt of row.report?.attempt_history||[]){const d=el('details');d.append(el('summary',`Lần thử ${attempt.attempt} · ${names[attempt.status]||attempt.status} · ${date(attempt.attempt_finished_at)}`));
      note(d,'AI biên tập',attempt.editor_model);note(d,'AI phản biện',attempt.critic_model);note(d,'Kết luận',attempt.critic?.reason||reasons[attempt.reason]||attempt.reason||'—');
      for(const [id,q] of Object.entries(attempt.rubric||{}))note(d,attempt.critic?.criteria?.[id]===true?'✓':attempt.critic?.criteria?.[id]===false?'✗':'—',q);parent.append(d);}
    if(!row.report?.attempt_history?.length)empty(parent,'Báo cáo cũ chưa ghi lịch sử từng lần gọi AI.');
    const links=el('div',undefined,'actions');for(const related of row.related||[])links.append(button(`#${related.review_id} · ${names[related.status]||related.status}`,()=>detail(related.review_id)));parent.append(el('h3','Các lần đánh giá của hội thoại này'),links);
  }
  async function detail(id,{scroll=true}={}){const seq=++detailSequence,root=$('conversation-review-detail');root.hidden=false;root.replaceChildren(el('p','Đang tải chi tiết…'));selected=id;
    try{const row=await api('/'+id);if(seq!==detailSequence)return;root.replaceChildren();const heading=el('div',undefined,'section-title');heading.append(el('h2',`#${row.review_id} · ${row.title}`),button('Đóng chi tiết',()=>{++detailSequence;selected=null;root.hidden=true;}));root.append(heading,badge(row.status,row.report?.failure_kind));
      const nav=el('nav',undefined,'review-detail-tabs'),body=el('div',undefined,'review-detail-body');nav.setAttribute('aria-label','Chi tiết báo cáo AI');
      for(const [label,render] of [['Đã sửa gì',changesView],['Hội thoại gốc',transcriptView],['AI phản biện',criticView],['Lịch sử',historyView]]){const b=button(label,()=>{body.replaceChildren();render(row,body);for(const x of nav.children)x.setAttribute('aria-pressed',String(x===b));});b.setAttribute('aria-pressed','false');nav.append(b);}root.append(nav,body);nav.firstElementChild.click();
      if(row.status==='rejected'&&row.can_request_revision&&['RuntimeError','TimeoutError','ValueError','retry_limit'].some(r=>r===(row.report||{}).reason||r===(row.report||{}).termination_reason)){
        const retryBox=el('div',undefined,'actions'),retryBtn=button('Thử lại',async()=>{retryBtn.disabled=true;try{const queued=await api('/'+row.review_id+'/revise',{feedback:'Thử lại do lỗi dịch vụ AI hoặc quá lượt thử.',expected_active_version_id:row.active_version_id});$('conversation-review-status').value='';offset=0;await load();await detail(queued.review_id);}catch(error){retryBtn.disabled=false;retryBox.append(el('p',error.message,'hint'));}},'primary');retryBox.append(retryBtn);root.append(retryBox);
      }
      const form=el('form',undefined,'review-revision'),label=el('label','Điều gì chưa phù hợp?'),input=el('textarea');input.required=true;input.minLength=5;input.maxLength=2000;input.placeholder='Ví dụ: Người gọi đã biết giờ hẹn, hãy tự nêu thời gian thay vì hỏi lại người chơi.';label.append(input);
      const submit=el('button','Yêu cầu AI sửa lại','primary');submit.type='submit';submit.disabled=!row.can_request_revision;const status=el('p',row.can_request_revision?'AI sẽ sửa trên phiên bản hiện hành và được model khác phản biện lại. Bản đang dùng chỉ đổi khi vượt kiểm tra.':'Chưa thể yêu cầu sửa lại: báo cáo đang xử lý, thiếu dấu vết gốc hoặc kịch bản chưa được phát hành.','hint');status.setAttribute('role','status');form.append(label,submit,status);root.append(form);
      form.onsubmit=async e=>{e.preventDefault();if(submit.disabled)return;submit.disabled=true;try{const queued=await api('/'+row.review_id+'/revise',{feedback:input.value.trim(),expected_active_version_id:row.active_version_id});$('conversation-review-status').value='';offset=0;await load();await detail(queued.review_id);}catch(error){status.textContent=error.message;submit.disabled=false;}};
      if(scroll)root.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});
    }catch(e){if(seq===detailSequence)root.replaceChildren(el('p',e.message));}
  }
  $('conversation-review-refresh').onclick=async()=>{await load();if(selected)await detail(selected,{scroll:false});};
  $('conversation-review-filter').onsubmit=e=>{e.preventDefault();if(!busy){offset=0;load();}};
  $('conversation-review-prev').onclick=()=>{if(!busy){offset=Math.max(0,offset-limit);load();}};
  $('conversation-review-next').onclick=()=>{if(!busy){offset+=limit;load();}};
  fetch('/api/auth/me',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(user=>{if(user?.role==='admin')load();}).catch(()=>{});
})();
