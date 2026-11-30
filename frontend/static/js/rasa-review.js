(() => {
  const $ = (id) => document.getElementById(`rasa-review-${id}`);
  const dialog = $("dialog");
  const endpoint = "/api/arena/admin/rasa-review";
  const pageSize = 50;
  let offset = 0;
  let busy = false;

  const intents = [
    ["", "Chờ duyệt"],
    ["verify", "Tự xác minh"],
    ["refuse", "Từ chối"],
    ["doubt", "Nghi ngờ"],
    ["comply", "Đồng ý làm theo"],
    ["share_sensitive", "Chia sẻ dữ liệu nhạy cảm"],
    ["transfer_money", "Chuyển tiền"],
    ["hang_up", "Dừng liên lạc"],
    ["unknown", "Chưa rõ ý định"],
    ["skip", "Bỏ qua"],
  ];

  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    if (className) element.className = className;
    return element;
  }

  async function request(path = "", method = "GET", body) {
    const response = await fetch(endpoint + path, {
      method,
      cache: "no-store",
      ...(body && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "Không thể xử lý yêu cầu duyệt mẫu.");
    }
    return data;
  }

  const opened = new Set();
  const timeFormat=new Intl.DateTimeFormat('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  function time(value) {const d=value?new Date(value):null;return d&&!Number.isNaN(d.getTime())?timeFormat.format(d):'—';}
  function render(data) {
    $("count").textContent = `${data.pending} chờ AI đánh giá · ${data.reviewed} đã xử lý`;
    const accounts=new Map(data.speakers.map((s,i)=>[s.speaker,{...s,name:s.username||`Tài khoản ${i+1}`} ]));
    const body=$("samples");body.replaceChildren();
    for(const sample of data.samples) {
      const audit=sample.checkeval||{};
      const row=node('tr','', 'rasa-compact-row');
      const text=node('td');const button=node('button',`› ${sample.text}`,'rasa-row-open');
      button.type='button';button.title=sample.text;text.append(button);
      const label=intents.find(([key])=>key===sample.intent)?.[1]||'Chờ gán nhãn';
      const intent=node('td',label,'rasa-clip');intent.title=label;
      const state=node('td');
      const status={approved:'Đã duyệt',rejected:'Đã loại',pending:'Chờ AI'}[audit.status]||'Dữ liệu cũ';
      state.append(node('span',status,'rasa-status '+(audit.status==='approved'?'is-approved':audit.status==='rejected'?'is-rejected':'')));
      const source=node('td',sample.style==='message'?'Tin nhắn':'Cuộc gọi','rasa-clip');
      const created=node('td',time(sample.created_at),'rasa-time');created.title=sample.created_at?'Thời điểm người chơi gửi câu · UTC+7':'Dữ liệu cũ chưa có thời gian mẫu.';
      row.append(text,intent,state,source,created);
      const detail=node('tr','','rasa-compact-detail');const cell=node('td');cell.colSpan=5;detail.append(cell);
      cell.append(node('p',sample.text,'rasa-full-text'));
      const account=accounts.get(sample.speaker);
      cell.append(node('p',`${account?.name||'Tài khoản'} · ${account?.split==='train'?'Huấn luyện':account?.split==='holdout'?'Kiểm thử':'Chưa chia nhóm'} · Model: ${audit.model||'—'} · Thời gian duyệt: ${time(sample.reviewed_at)}`));
      if(audit.reason)cell.append(node('p',audit.reason));
      if(audit.trace){
        const checks=node('details');checks.append(node('summary',`CheckEval: ${audit.trace.passed}/${audit.trace.total} tiêu chí đạt`));
        for(const item of audit.trace.items||[])checks.append(node('p',`${item.passed?'✓':'✗'} ${item.question}`));cell.append(checks);
      }
      detail.hidden=!opened.has(sample.sample);button.setAttribute('aria-expanded',String(!detail.hidden));
      const toggle=()=>{detail.hidden=!detail.hidden;button.setAttribute('aria-expanded',String(!detail.hidden));if(detail.hidden)opened.delete(sample.sample);else opened.add(sample.sample);};
      row.onclick=toggle;button.onclick=event=>{event.stopPropagation();toggle();};
      body.append(row,detail);
    }
    if(!data.samples.length){const row=node('tr'),cell=node('td','Không có mẫu trong danh sách này.');cell.colSpan=5;row.append(cell);body.append(row);}
    $("pages").hidden = data.total <= pageSize;
    $("prev").disabled = offset === 0;
    $("next").disabled = offset + pageSize >= data.total;
    $("range").textContent = `${data.total?offset+1:0}–${offset+data.samples.length} / ${data.total}`;
  }

  async function run(action) {
    if (busy) return false;
    busy = true;
    $("error").hidden = true;
    dialog.setAttribute("aria-busy", "true");
    dialog.querySelector(".rasa-review-columns").inert = true;
    $("filter").disabled = true;
    $("collect").disabled = true;
    try {
      const result = action ? await action() : null;
      let data = await request(`?status=${$("filter").value}&offset=${offset}&limit=${pageSize}`);
      if (!data.samples.length && offset > 0) {
        offset = 0;
        data = await request(`?status=${$("filter").value}&limit=${pageSize}`);
      }
      render(data);
      if (result?.added != null) $("count").textContent += ` · Thêm ${result.added} mẫu`;
      return true;
    } catch (error) {
      $("error").textContent = error.message;
      $("error").hidden = false;
      return false;
    } finally {
      busy = false;
      dialog.removeAttribute("aria-busy");
      dialog.querySelector(".rasa-review-columns").inert = false;
      $("filter").disabled = false;
      $("collect").disabled = false;
    }
  }

  setInterval(()=>{if(document.body.dataset.workspace==='rasa'&&!document.hidden&&!busy)void run();},30000);
  document.addEventListener("arena:viewchange", event => {
    if(event.detail.mode!=="rasa")return;
    offset = 0;
    opened.clear();
    run();
  });
  $("collect").addEventListener("click", () => run());
  $("filter").addEventListener("change", () => { if(busy)return;offset = 0;opened.clear();run(); });
  $("prev").addEventListener("click", () => { if(busy)return;offset -= pageSize;opened.clear();run(); });
  $("next").addEventListener("click", () => { if(busy)return;offset += pageSize;opened.clear();run(); });
})();
