(() => {
  'use strict';
  const $=id=>document.getElementById('admin-llm-'+id);
  const dialog=$('dialog');if(!dialog)return;
  const intents={verify:'Tự xác minh',refuse:'Từ chối',doubt:'Nghi ngờ',comply:'Đồng ý',share_sensitive:'Chia sẻ dữ liệu',transfer_money:'Chuyển tiền',hang_up:'Dừng liên lạc',unknown:'Chưa rõ'};
  const reviewNames={legacy:'Dữ liệu cũ',pending:'Chờ AI đánh giá',approved:'Đã duyệt',rejected:'Đã loại'};
  const reasons={awaiting_review:'Đang chờ AI đánh giá',review_rejected:'Đã bị loại khỏi kho dùng lại',basic_check_failed:'Không đạt bộ lọc cơ bản hiện tại',disabled:'Câu đã bị tắt',negative_preference:'Mức ưu tiên âm',old_prompt:'Khác phiên bản prompt hiện tại',missing_context:'Chưa có khóa bối cảnh (dữ liệu cũ)',missing_match_key:'Không có khóa khớp câu người chơi',unknown_intent:'Ý định chưa rõ',terminal_node:'Bước kết thúc dùng câu cố định',scenario_not_published:'Kịch bản chưa được phát hành'};
  let scenario=null,page=1;
  const size=20;
  function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;}
  function entries(){
    return (scenario?.nodes||[]).flatMap(node=>(node.lines||[]).filter(line=>line.source==='llm').map(line=>({...line,node})));
  }
  function render(){
    const all=entries(),search=$('search').value.trim().toLocaleLowerCase('vi'),state=$('state').value;
    const rows=all.filter(line=>(!search||line.line_text.toLocaleLowerCase('vi').includes(search))&&(state==='all'||(state==='candidate'?line.cache_candidate:state==='blocked'?!line.cache_candidate:(line.review_status||'legacy')===state)));
    const pages=Math.max(1,Math.ceil(rows.length/size));page=Math.max(1,Math.min(page,pages));
    $('list').replaceChildren();
    $('title').textContent=scenario?`${scenario.title} · Câu LLM đã lưu`:'Câu LLM đã lưu';
    const eligible=all.filter(l=>l.cache_candidate).length,pending=all.filter(l=>l.review_status==='pending').length;
    $('status').textContent=`Đủ điều kiện: ${eligible}/${all.length} (${all.length?(eligible/all.length*100).toLocaleString('vi-VN',{maximumFractionDigits:1}):0}%) · Chờ đánh giá: ${pending} · Phiên bản kịch bản ${scenario?.revision??'—'} · ${all.length} câu LLM đã lưu · ${rows.length} câu phù hợp bộ lọc`;
    if(!rows.length)$('list').append(el('p','llm-library-note',all.length?'Không có câu phù hợp bộ lọc.':'Phiên bản kịch bản này chưa có câu LLM được lưu. Câu LLM mới qua kiểm tra sẽ được lưu vào danh sách chờ đánh giá.'));
    for(const line of rows.slice((page-1)*size,page*size)){
      const row=el('article','llm-library-row');
      const content=el('div');content.append(el('p','llm-library-text',line.line_text));
      content.append(el('small','llm-library-meta',`#${line.line_id} · ${line.node.node_key} · ${intents[line.intent]||line.intent||'Chưa gắn ý định'}${line.is_reprompt?' · Hỏi lại':''}`));
      const info=el('details','llm-library-info');info.append(el('summary','','Thông tin câu'));
      const created=line.created_at?new Date(line.created_at).toLocaleString('vi-VN'):'Chưa ghi nhận';
      info.append(el('p','',`Model: ${line.model||'Chưa ghi nhận'} · Prompt: ${line.prompt_version||'Chưa ghi nhận'} · Tạo: ${created}`));
      info.append(el('p','',`Kiểm tra cơ bản hiện tại: ${line.basic_check_passed?'Đạt':'Không đạt'}; tính phù hợp bối cảnh được kiểm tra khi chọn câu.`));
      info.append(el('p','',`Trạng thái duyệt: ${reviewNames[line.review_status||'legacy']} · ${line.depends_on_context?'Phụ thuộc ngữ cảnh; chỉ khớp chính xác câu người chơi và toàn bộ khóa bối cảnh.':'Vẫn phải khớp ý định, bước và bối cảnh khi dùng lại.'}`));
      content.append(info);
      const eligibility=el('div','llm-library-eligibility');
      eligibility.append(el('span','llm-library-badge'+(line.cache_candidate?' is-candidate':''),line.cache_candidate?'Đủ điều kiện sơ bộ':'Chưa đủ điều kiện dùng lại'));
      for(const reason of line.cache_blockers||[])eligibility.append(el('small','',reasons[reason]||reason));
      eligibility.append(el('small','',reviewNames[line.review_status||'legacy']));
      if(line.judge_model)eligibility.append(el('small','',`AI đánh giá: ${line.judge_model}`));
      if(line.judge_reason)eligibility.append(el('small','',`Kết quả: ${line.judge_reason}`));
      if(line.judge_attempts)eligibility.append(el('small','',`Đã xử lý ${line.judge_attempts}/3 lần`));
      const usage=el('div','llm-library-usage',`${line.use_count??0} lần dùng lại trước đây`);usage.append(el('small','',`Ưu tiên: ${line.preference_score??0}`));
      row.append(content,eligibility,usage);$('list').append(row);
    }
    $('prev').disabled=page<=1;$('next').disabled=page>=pages;$('page').textContent=`Trang ${page}/${pages}`;
  }
  document.addEventListener('arena:admin-scenario-selected',event=>{
    const changed=scenario?.key!==event.detail?.key;scenario=event.detail;$('open').disabled=!scenario;$('refresh').disabled=false;
    if(changed){page=1;$('search').value='';$('state').value='all';}
    if(dialog.open)render();
  });
  document.addEventListener('arena:admin-library-error',event=>{
    $('refresh').disabled=false;if(dialog.open)$('status').textContent=`Không tải lại được: ${event.detail}`;
  });
  $('open').onclick=()=>{if(!scenario)return;render();if(!dialog.open)dialog.show();$('search').focus();$('refresh').click();};
  $('close').onclick=()=>{dialog.close();$('open').focus();};
  dialog.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();$('close').click();}});
  document.addEventListener('arena:viewchange',event=>{if(event.detail.mode!=='scenarios'&&dialog.open)dialog.close();});
  $('filters').onsubmit=event=>{event.preventDefault();page=1;render();};
  $('search').oninput=$('state').onchange=()=>{page=1;render();};
  $('prev').onclick=()=>{page--;render();};$('next').onclick=()=>{page++;render();};
  $('refresh').onclick=()=>{$('refresh').disabled=true;$('status').textContent='Đang tải lại kho lời thoại…';document.dispatchEvent(new CustomEvent('arena:admin-library-refresh'));};
})();
