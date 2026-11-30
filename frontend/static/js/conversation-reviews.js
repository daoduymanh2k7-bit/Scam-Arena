(() => {
  const panel=document.getElementById('conversation-review-panel');if(!panel)return;
  const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
  let offset=0,busy=false;const limit=50;
  const names={pending:'Chờ / thử lại',published:'Đã phát hành',no_change:'Giữ nguyên',rejected:'Không đạt',incomplete:'Thiếu dấu vết gốc',stale:'Phiên bản đã đổi'};
  const date=value=>value?new Date(value).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}):'—';
  async function load(){if(busy)return;busy=true;try{
    const res=await fetch(`/api/practice/admin/conversation-reviews?offset=${offset}&limit=${limit}`,{cache:'no-store'});
    if(!res.ok)throw Error('Chưa tải được báo cáo cải tiến.');const data=await res.json();
    const list=document.getElementById('conversation-review-list');list.replaceChildren();
    for(const r of data.rows){const card=el('details');card.style.cssText='border-top:1px solid #e5dfee;padding:8px 0;font-size:12px';
      const report=r.report||{};card.append(el('summary',`#${r.review_id} · ${r.title} · ${names[r.status]||r.status} · ${date(r.created_at)}`));
      card.append(el('p',`AI sửa: ${report.editor_model||'—'} · AI phản biện: ${report.critic_model||'—'} · Rubric: ${report.rubric_version||'—'}`));
      card.append(el('p',`Kết luận: ${report.critic?.reason||report.reason||'Chưa có kết luận'} · Bản gốc: ${r.version_id} · Phiên bản phát hành: ${report.published_version_id||'—'}`));
      for(const issue of report.proposal?.issues||[])card.append(el('p',`Lượt ${issue.turn}: “${issue.evidence}” — ${issue.problem}`));
      for(const change of report.tested_changes||[])card.append(el('p',`${change.stage}/${change.field} · Trước: ${Array.isArray(change.before)?change.before.join(' '):change.before} · Sau: ${Array.isArray(change.after)?change.after.join(' '):change.after}`));
      for(const [id,q] of Object.entries(report.rubric||{}))card.append(el('p',`${report.critic?.criteria?.[id]===true?'✓':report.critic?.criteria?.[id]===false?'✗':'—'} ${q}`));
      if(report.questions?.length)card.append(el('p',`Câu hỏi bổ sung: ${report.questions[0].question} · Hiệu chuẩn: ${({passed:'Đạt kiểm tra sơ bộ',failed:'Không đạt',candidate:'Chờ kiểm tra'}[report.calibration_status]||'Chờ kiểm tra')}`));list.append(card);
    }
    document.getElementById('conversation-review-count').textContent=`${data.total?offset+1:0}–${offset+data.rows.length} / ${data.total}`;
    document.getElementById('conversation-review-prev').disabled=offset===0;
    document.getElementById('conversation-review-next').disabled=offset+limit>=data.total;
    if(!data.rows.length)list.append(el('p','Chưa có báo cáo. Bot tự chạy sau các cuộc gọi đã kết thúc; cuộc gọi thiếu dấu vết gốc không được tự sửa.'));
  }catch(e){document.getElementById('conversation-review-count').textContent=e.message;}finally{busy=false;}}
  document.getElementById('conversation-review-refresh').onclick=load;
  document.getElementById('conversation-review-prev').onclick=()=>{if(!busy){offset=Math.max(0,offset-limit);load();}};
  document.getElementById('conversation-review-next').onclick=()=>{if(!busy){offset+=limit;load();}};
  fetch('/api/auth/me',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(user=>{if(user?.role==='admin'){panel.hidden=false;load();}}).catch(()=>{});
})();
