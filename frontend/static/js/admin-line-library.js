(() => {
  'use strict';
  const $=id=>document.getElementById('admin-llm-'+id),dialog=$('dialog');if(!dialog)return;
  const names={legacy:'Dữ liệu cũ',pending:'Chờ AI',approved:'Đã duyệt',rejected:'Đã loại'};
  let offset=0,total=0,sequence=0,controller=null,debounce=null;
  const limit=50;
  const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
  async function request(path,signal){const r=await fetch('/api/arena/admin/lines'+path,{cache:'no-store',signal});const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Chưa tải được danh sách.');return data;}
  const timeFormat=new Intl.DateTimeFormat('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const formatTime=value=>{const date=value?new Date(value):null;return date&&!Number.isNaN(date.getTime())?timeFormat.format(date):'—';};
  function addDetail(row,line,button){
    let detail=null;
    const toggle=async()=>{
      if(detail){const open=detail.hidden;detail.hidden=!open;button.setAttribute('aria-expanded',String(open));return;}
      detail=el('tr','llm-catalog-detail');const cell=el('td');cell.colSpan=5;cell.textContent='Đang tải chi tiết…';detail.append(cell);row.after(detail);button.setAttribute('aria-expanded','true');
      try{
        const data=await request('/'+encodeURIComponent(line.line_id));if(!detail.isConnected)return;
        cell.replaceChildren();
        cell.append(el('p','',`#${data.line_id} · ${data.scenario_title} · phiên bản ${data.revision}${data.active_version?'':' (cũ)'} · bước ${data.node_key}`));
        cell.append(el('p','','Người chơi: '+(data.trigger_text||'Dữ liệu cũ chưa lưu câu kích hoạt.')),el('p','','AI: '+data.line_text));
        cell.append(el('p','',`Model tạo: ${data.model||'—'} · Model duyệt: ${data.judge_model||'—'} · Đã dùng lại: ${data.use_count||0} lần`));
        cell.append(el('p','',data.cache_candidate?'Đủ điều kiện sơ bộ; vẫn phải khớp ý định, bước và bối cảnh.':'Chưa đủ điều kiện dùng lại: '+(data.cache_blockers||[]).join(', ')));
        if(data.judge_reason)cell.append(el('p','','Lý do: '+data.judge_reason));
        if(data.judge_checklist){const checks=el('details');checks.append(el('summary','',`CheckEval: ${data.judge_checklist.passed}/${data.judge_checklist.total} tiêu chí đạt`));for(const item of data.judge_checklist.items||[])checks.append(el('p','',`${item.passed?'✓':'✗'} ${item.question}`));cell.append(checks);}
      }catch(e){if(detail.isConnected)cell.textContent=e.message;}
    };
    button.onclick=event=>{event.stopPropagation();void toggle();};row.onclick=()=>void toggle();
  }
  function render(data){
    total=data.total;$('list').replaceChildren();dialog.querySelector('.llm-catalog-scroll').scrollTop=0;
    for(const line of data.rows){
      const row=el('tr','llm-catalog-row');row.dataset.lineId=line.line_id;
      const scenario=el('td');const button=el('button','llm-catalog-open','› '+(line.scenario_title||line.scenario_key));button.type='button';button.title=`Xem chi tiết câu #${line.line_id} · phiên bản ${line.revision}`;button.setAttribute('aria-expanded','false');scenario.append(button);
      const trigger=el('td','llm-catalog-clip',line.trigger_text||'—');trigger.title=line.trigger_text||'Chưa có câu kích hoạt';
      const reply=el('td','llm-catalog-clip',line.line_text);reply.title=line.line_text;
      const state=el('td');state.append(el('span','llm-library-badge '+(line.review_status==='approved'?'is-candidate':''),names[line.review_status]||'Dữ liệu cũ'));
      const time=el('td','llm-catalog-time',formatTime(line.created_at));time.title='Thời gian tạo câu · Giờ Việt Nam (UTC+7)';
      row.append(scenario,trigger,reply,state,time);$('list').append(row);addDetail(row,line,button);
    }
    if(!data.rows.length){const row=el('tr'),cell=el('td','','Không có câu phù hợp.');cell.colSpan=5;row.append(cell);$('list').append(row);}
    const selected=$('scenario').value;$('scenario').replaceChildren(new Option('Tất cả kịch bản',''),...data.scenarios.map(s=>new Option(s.title||s.key,s.key)));$('scenario').value=selected;
    $('status').textContent=`${total} câu · Bao gồm mọi phiên bản kịch bản · Bấm một dòng để xem đầy đủ.`;
    $('page').textContent=`${total?offset+1:0}–${Math.min(total,offset+limit)} / ${total}`;
    $('prev').disabled=offset===0;$('next').disabled=offset+limit>=total;
  }
  async function load(){
    clearTimeout(debounce);controller?.abort();controller=new AbortController();const run=++sequence;
    $('refresh').disabled=true;$('status').textContent='Đang tải…';$('prev').disabled=$('next').disabled=true;
    try{
      const query=new URLSearchParams({q:$('search').value.trim(),state:$('state').value,scenario:$('scenario').value,offset:String(offset),limit:String(limit)});
      const data=await request('?'+query,controller.signal);if(run!==sequence)return;
      if(offset>=data.total&&offset>0){offset=0;void load();return;}
      render(data);
    }catch(e){if(run===sequence&&e.name!=='AbortError'){$('list').replaceChildren();$('status').textContent=e.message;}}
    finally{if(run===sequence)$('refresh').disabled=false;}
  }
  $('open').disabled=false;$('open').textContent='Tất cả câu LLM';
  $('open').onclick=()=>{if(!dialog.open)dialog.show();$('title').textContent='Tất cả câu LLM';void load();};
  $('close').onclick=()=>{dialog.close();$('open').focus();};
  dialog.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();$('close').click();}});
  document.addEventListener('arena:viewchange',event=>{
    if(event.detail.mode!=='scenarios'&&dialog.open)dialog.close();
    if(event.detail.mode==='login'){sequence++;controller?.abort();clearTimeout(debounce);$('list').replaceChildren();offset=total=0;}
  });
  $('filters').onsubmit=e=>{e.preventDefault();offset=0;void load();};
  $('search').oninput=()=>{clearTimeout(debounce);debounce=setTimeout(()=>{offset=0;void load();},250);};
  $('state').onchange=$('scenario').onchange=()=>{offset=0;void load();};
  $('approved').onclick=()=>{$('state').value='approved';offset=0;void load();};
  $('refresh').onclick=()=>void load();$('prev').onclick=()=>{offset=Math.max(0,offset-limit);void load();};$('next').onclick=()=>{offset+=limit;void load();};
})();
