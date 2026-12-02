(() => {
  'use strict';
  let recorder=null,key=null,panel=null;
  function persist(){if(key&&recorder?.data)try{localStorage.setItem(key,JSON.stringify(recorder.data));}catch{}}
  function render(){
    if(!panel)return;
    const report=recorder.export(),s=report?.summary;
    panel.querySelector('[data-measure-status]').textContent=!s?'Chưa có đợt đo. Bấm Bắt đầu đo trước khi nói.':
      `${report.ended_at?'Đã dừng':'Đang ghi'} · ${s.success}/${s.attempts} lượt phát được đoạn đầu (${s.success_rate===null?'—':(s.success_rate*100).toFixed(1)+'%'}) · ${s.failed} lỗi · ${s.cancelled} hủy · ${s.greeting} lượt chào · ${s.pending} đang chờ.`;
    panel.querySelector('[data-measure-results]').textContent=s?Object.entries(s.groups).map(([origin,g])=>
      `${origin==='estimated_speech_end'?'Từ tiếng nói cuối (ước tính VAD)':'Từ lúc chốt đoạn'}: n=${g.n}, P50=${g.p50_ms??'—'} ms, P95=${g.p95_ms??'—'} ms.`).join('\n'):'';
    panel.querySelector('[data-measure-start]').disabled=!!report&&!report.ended_at;
    panel.querySelector('[data-measure-stop]').disabled=!report||!!report.ended_at;
    panel.querySelectorAll('[data-export]').forEach(b=>b.disabled=!report);
  }
  function download(format){
    const content=format==='json'?JSON.stringify(recorder.export(),null,2):recorder.csv();
    const url=URL.createObjectURL(new Blob([content],{type:format==='json'?'application/json':'text/csv;charset=utf-8'}));
    const link=document.createElement('a');link.href=url;link.download=`scam-arena-measurement-${new Date().toISOString().replaceAll(':','-')}.${format}`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function activate(user){
    if(user?.role!=='admin'||panel)return;
    key=`scam-arena.measurement.v1:${user.username}`;
    let saved=null;try{saved=JSON.parse(localStorage.getItem(key));}catch{}
    if(saved?.version!==1||!Array.isArray(saved.rows)||saved.rows.length>1000)saved=null;
    recorder=new MeasurementCore.Recorder(saved);
    if(saved&&!saved.ended_at)recorder.stop(); // Reloaded pending attempts were interrupted.
    panel=document.createElement('details');panel.className='admin-measurement';
    panel.innerHTML=`<summary>Bộ đo trải nghiệm (admin)</summary>
      <p>Chỉ ghi các lượt nói trong tab này, không ghi âm hay nội dung hội thoại. Không tạo yêu cầu AI mới.</p>
      <label>Điều kiện thử<input data-measure-note maxlength="300" placeholder="Ví dụ: laptop, Chrome, Wi-Fi, 1 người"></label>
      <div><button type="button" data-measure-start>Bắt đầu đo</button><button type="button" data-measure-stop>Dừng đo</button><button type="button" data-export="json">Xuất JSON</button><button type="button" data-export="csv">Xuất CSV</button></div>
      <p data-measure-status role="status"></p><p data-measure-results></p>
      <small>Đợt mới thay báo cáo cũ: hãy xuất trước. Giới hạn 1.000 lượt. P50/P95 chỉ tính lượt phát thành công; lỗi vẫn được đếm. Lượt chào và lượt hủy ghi riêng. Số liệu không tự đánh giá độ đúng AI hay chi phí.</small>`;
    document.querySelector('#call-static-screen .call-scenario-picker')?.append(panel);
    panel.querySelector('[data-measure-start]').onclick=()=>{recorder.start(panel.querySelector('[data-measure-note]').value);persist();render();};
    panel.querySelector('[data-measure-stop]').onclick=()=>{recorder.stop();persist();render();};
    panel.querySelectorAll('[data-export]').forEach(b=>b.onclick=()=>download(b.dataset.export));
    persist();render();
  }
  window.ArenaMeasurement={
    begin(){const row=recorder?.begin();persist();render();return row;},
    finish(row,status,timing,metadata){if(recorder?.complete(row,status,timing,metadata)){persist();render();}}
  };
  document.addEventListener('arena:authenticated',event=>activate(event.detail.user));
  activate(window.ArenaCurrentUser);
})();
