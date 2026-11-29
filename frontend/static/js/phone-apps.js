/* Home screen and simulated apps. Call lifecycle stays in app-mode.js. */
(() => {
  'use strict';
  const make=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
  const catalog=[['bank','Ngân hàng','Tài khoản và giao dịch'],['services','Dịch vụ','Đơn hàng, lịch hẹn, hỗ trợ'],['inbox','Hộp thư','Tin nhắn SMS và Mail']];
  const sections={bank:[['overview','Trang chủ'],['activity','Giao dịch']],services:[['overview','Trang chủ'],['orders','Đơn hàng'],['appointments','Lịch hẹn'],['notifications','Thông báo'],['support','Hỗ trợ']]};
  const symbols={
    phone:'<path d="M6 3h4l2 5-3 2a15 15 0 0 0 5 5l2-3 5 2v4a3 3 0 0 1-3 3C9 20 4 15 3 6a3 3 0 0 1 3-3Z"/>',
    bank:'<path d="m3 9 9-6 9 6H3Zm2 3v7m5-7v7m4-7v7m5-7v7M3 21h18"/>',
    services:'<rect x="4" y="6" width="16" height="15" rx="2"/><path d="M8 3v6m8-6v6M4 12h16m-10 5 2 2 4-4"/>',
    inbox:'<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7 8 6 8-6"/>'
  };
  class PhoneApps {
    constructor(inbox){
      this.inbox=inbox;inbox.apps=this;this.active=false;this.sequence=0;
      this.launcher=inbox.screen.querySelector('.phone-home');
      if(this.launcher)this.launcher.onclick=()=>this.home();
      const home=make('button','phone-inbox-back phone-app-home','‹ Màn hình chính');home.type='button';home.onclick=()=>this.home();inbox.overlay.querySelector('header').prepend(home);
      const strip=inbox.overlay.querySelector('.phone-return-call');strip.textContent='Đang gọi · chạm để quay lại';strip.setAttribute('aria-label','Quay lại cuộc gọi đang diễn ra');
      strip.append(make('span','phone-call-strip-status',''));
      const clock=inbox.screen.querySelector('#phone-clock');
      if(clock){this.clockObserver=new MutationObserver(()=>this.updateClock());this.clockObserver.observe(clock,{childList:true,characterData:true,subtree:true});}
      this.home();
    }
    view(name){
      const i=this.inbox;i.screen.dataset.phoneView=name;i.overlay.dataset.view=name;
      i.screen.querySelectorAll('.phone-caller,.phone-actions,.phone-preview-label').forEach(el=>el.inert=name!=='call');
    }
    updateClock(){
      const i=this.inbox;
      const clock=i.content.querySelector('.phone-home-clock');if(clock)clock.textContent=i.screen.querySelector('#phone-clock')?.textContent||new Date().toLocaleTimeString('vi-VN',{hour:'2-digit',minute:'2-digit'});
    }
    updateBadge(unread){
      this.unread=unread;
      const badge=this.inbox.content.querySelector('[data-home-unread]');if(badge){badge.textContent=unread||'';badge.hidden=!unread;}
    }
    reset(){this.sequence++;this.active=false;this.unread=0;}
    openInboxView(){this.view('app');this.active=false;this.sequence++;}
    showCall(){
      const i=this.inbox;this.sequence++;this.active=false;clearInterval(i.expiryTimer);
      i.overlay.hidden=true;this.view('call');
      i.screen.querySelector('.phone-actions:not([hidden]) button:not(:disabled)')?.focus({preventScroll:true});
      i.next();
    }
    stateChanged(state){
      if(state==='idle'||state==='ended')this.home();else this.showCall();
    }
    prepare(title){
      const i=this.inbox;this.active=true;this.sequence++;i.hideNotice();clearInterval(i.expiryTimer);i.openId=null;
      this.view('app');
      i.overlay.hidden=false;i.overlay.querySelector('h3').textContent=title;i.overlay.querySelector('nav').hidden=true;i.overlay.querySelector('.phone-inbox-back:not(.phone-app-home)').hidden=true;
      i.clearContent();i.status.textContent='';
    }
    tile(id,name){
      const button=make('button','phone-app-tile');button.type='button';button.dataset.phoneApp=id;
      const icon=make('span','phone-app-icon '+id);icon.setAttribute('aria-hidden','true');icon.innerHTML='<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+symbols[id]+'</svg>';
      button.append(icon,make('strong','',name));
      if(id==='inbox'){const badge=make('span','phone-home-unread');badge.dataset.homeUnread='';icon.append(badge);}
      button.onclick=()=>{if(id==='phone')this.showCall();else if(id==='inbox'){this.inbox.tab='all';this.inbox.showList();}else void this.show(id,'overview');};
      return button;
    }
    home(){
      this.prepare('Màn hình chính');this.view('home');const i=this.inbox;
      const home=make('div','phone-home-screen');
      const clock=make('div','phone-home-clock');clock.setAttribute('aria-hidden','true');
      const date=make('p','phone-home-date',new Date().toLocaleDateString('vi-VN',{weekday:'long',day:'numeric',month:'long'}));
      const grid=make('div','phone-app-grid');for(const [id,name] of catalog)grid.append(this.tile(id,name));
      const label=make('p','phone-home-note',i.callEnded?'Cuộc gọi đã kết thúc':'Chỉ có dữ liệu mô phỏng');
      const dock=make('div','phone-home-dock');dock.setAttribute('aria-label','Thanh ứng dụng thường dùng');dock.append(this.tile('phone','Điện thoại'));
      home.append(clock,date,grid,label,dock);i.content.append(home);this.updateClock();this.updateBadge(this.unread||0);
      if(i.session&&!i.callEnded)i.next();
    }
    keypad(){
      if(this.inbox.screen.dataset.callState!=='active')return;
      this.prepare('Bàn phím');
      const note=make('p','phone-app-note','Bàn phím mô phỏng; các phím không được gửi cho người gọi.');
      const output=make('output','phone-keypad-output','');output.setAttribute('aria-label','Các phím đã bấm');
      const keys=make('div','phone-keypad');
      for(const key of ['1','2','3','4','5','6','7','8','9','*','0','#']){const b=make('button','',key);b.type='button';b.onclick=()=>{output.textContent=(output.textContent+key).slice(-12);};keys.append(b);}
      const clear=make('button','phone-app-secondary','Xóa');clear.type='button';clear.onclick=()=>{output.textContent=output.textContent.slice(0,-1);};
      this.inbox.content.append(note,output,keys,clear);
    }
    async show(id,section){
      const i=this.inbox;this.prepare(catalog.find(a=>a[0]===id)[1]);
      const sequence=this.sequence,session=i.session,generation=i.generation;
      const nav=make('nav','phone-app-sections');nav.classList.toggle('is-overview',id==='services'&&section==='overview');nav.setAttribute('aria-label','Các mục trong ứng dụng');
      for(const [key,name] of sections[id]){const b=make('button','',name);b.type='button';b.dataset.phoneSection=key;b.setAttribute('aria-pressed',String(key===section));b.onclick=()=>void this.show(id,key);nav.append(b);}
      const view=make('article','phone-app-view');view.setAttribute('aria-live','polite');i.content.append(nav,view);
      const current=()=>sequence===this.sequence&&session===i.session&&generation===i.generation&&this.active;
      if(!session){view.append(make('p','','Bắt đầu một cuộc gọi để kiểm tra ứng dụng theo tình huống.'));return;}
      if(i.callEnded){view.append(make('p','','Cuộc gọi đã kết thúc. Hãy bắt đầu tình huống mới để kiểm tra.'));return;}
      view.append(make('p','','Đang mở mục…'));
      try{
        const response=await fetch(`/api/voice/phone/${encodeURIComponent(session)}/apps/check`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({app_id:id,section})});
        const result=await response.json();if(!current()||i.callEnded)return;
        if(!response.ok)throw Error(result.detail||'Chưa kiểm tra được ứng dụng.');
        view.replaceChildren();view.dataset.status=result.status;
        view.append(make('span','phone-app-state '+result.status,result.status==='issue'?'Có lỗi mô phỏng':'Hoạt động bình thường'),make('h4','',result.title),make('p','',result.detail));
        if(id==='bank'&&section==='overview'){
          const card=make('div','phone-bank-card');card.append(make('small','','TÀI KHOẢN MÔ PHỎNG'),make('strong','','Đang hoạt động'),make('span','','Không kết nối ngân hàng thật'));view.append(card);
        }
        if(result.official_detail)view.append(make('h4','','Hỗ trợ chính thức'),make('p','',result.official_detail));
        if(result.checked_context)view.append(make('small','phone-app-recorded','Đã ghi nhận bạn kiểm tra đúng mục của tình huống.'));
        if(id==='services'&&section==='overview'&&i.utilities&&!i.utilityLauncher?.hidden){const tools=make('button','phone-app-secondary','Tiện ích cuộc gọi');tools.type='button';tools.onclick=()=>i.showTools();view.append(tools);}
        const retry=make('button','phone-app-secondary','Kiểm tra lại mục này');retry.type='button';retry.onclick=()=>void this.show(id,section);view.append(retry);
      }catch(error){if(!current())return;view.replaceChildren(make('p','',error.message));const retry=make('button','phone-app-secondary','Thử lại');retry.type='button';retry.onclick=()=>void this.show(id,section);view.append(retry);}
    }
  }
  window.PhoneApps=PhoneApps;
})();
