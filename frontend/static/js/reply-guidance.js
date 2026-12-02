(() => {
  'use strict';
  const dialog=document.getElementById('reply-guidance');if(!dialog)return;
  const check=document.getElementById('reply-guidance-check');
  const confirm=document.getElementById('reply-guidance-confirm');
  const error=document.getElementById('reply-guidance-error');
  const demo=document.getElementById('reply-demo-next');
  let user=null,pending=false,saving=false,generation=0,demoStep=0;
  const guideVersion='contribute-call-v2';
  const receiptKey=name=>'arena:reply-guidance:'+guideVersion+':'+name;
  function hasSeenGuide(nextUser){try{return localStorage.getItem(receiptKey(nextUser.username))==='seen';}catch(_){return false;}}
  function resetDemo(){
    demoStep=0;
    document.getElementById('reply-demo-step').textContent='Câu chưa phù hợp';
    document.getElementById('reply-demo-text').textContent='Anh/chị có tiện nghe máy không ạ?';
    document.getElementById('reply-demo-explanation').textContent='Câu này hỏi lại điều đã biết. Bấm nút trên để thử đổi câu.';
    demo.textContent='↻ Tạo câu trả lời khác';
  }
  function open(){
    if(dialog.open)return;
    resetDemo();check.checked=false;confirm.disabled=true;error.hidden=true;
    dialog.showModal();
  }
  function showRequired(){
    if(!pending||!user||user.onboarding_completed===false||document.body.dataset.authenticated!=='true'||document.getElementById('quick-tutorial')?.open)return;
    open();
  }
  demo.onclick=()=>{
    if(demoStep===2){resetDemo();return;}
    demoStep++;
    document.getElementById('reply-demo-step').textContent=demoStep===1?'Vẫn chưa phù hợp':'Câu phù hợp hơn';
    document.getElementById('reply-demo-text').textContent=demoStep===1?'Tôi gọi để hỏi anh/chị có đang chờ nhận hàng không.':'Vâng, tôi đợi ở sảnh nhé. Cảm ơn anh/chị, chào anh/chị!';
    document.getElementById('reply-demo-explanation').textContent=demoStep===1?'Vẫn hỏi lại việc bạn đã xác nhận. Có thể bấm thêm một lần nữa.':'Câu mới bám đúng câu bạn vừa nói và kết thúc tự nhiên. Bạn có thể tiếp tục cuộc gọi. Đây chỉ là ví dụ, không gửi góp ý thật.';
    demo.textContent=demoStep===2?'↺ Xem lại ví dụ':'↻ Tạo câu trả lời khác';
  };
  check.onchange=()=>{confirm.disabled=!check.checked||saving;};
  confirm.onclick=async()=>{
    if(!check.checked||saving)return;
    if(!pending){dialog.close();return;}
    const requestGeneration=generation;
    saving=true;confirm.disabled=true;check.disabled=true;error.hidden=true;confirm.textContent='Đang lưu xác nhận…';
    try{
      const response=await fetch('/api/auth/retry-guidance/complete',{method:'POST',credentials:'same-origin'});
      if(!response.ok)throw new Error('Không lưu được xác nhận. Hãy kiểm tra kết nối và bấm lại.');
      if(requestGeneration!==generation)return;
      pending=false;user.retry_guidance_completed=true;
      try{localStorage.setItem(receiptKey(user.username),'seen');}catch(_){}
      dialog.close();
    }catch(e){if(requestGeneration===generation){error.textContent=e.message;error.hidden=false;}}
    finally{if(requestGeneration===generation){saving=false;check.disabled=false;confirm.disabled=!check.checked;confirm.textContent='Đã hiểu — tiếp tục';}}
  };
  dialog.addEventListener('cancel',event=>{if(pending){event.preventDefault();error.hidden=false;error.textContent='Vui lòng xem hướng dẫn và xác nhận bên dưới trước khi tiếp tục.';}});
  dialog.addEventListener('close',()=>queueMicrotask(showRequired));
  document.addEventListener('arena:onboarding-complete',()=>{if(user)user.onboarding_completed=true;queueMicrotask(showRequired);});
  document.getElementById('quick-tutorial')?.addEventListener('close',()=>queueMicrotask(showRequired));
  document.getElementById('reply-guidance-replay').onclick=open;
  document.addEventListener('arena:viewchange',event=>{
    if(event.detail.mode==='login'){user=null;pending=false;generation++;if(dialog.open)dialog.close();}
    else queueMicrotask(showRequired);
  });
  function authenticated(nextUser){
    generation++;user=nextUser||null;pending=!!user&&(!user.retry_guidance_completed||!hasSeenGuide(user));saving=false;
    check.disabled=false;confirm.textContent='Đã hiểu — tiếp tục';
    queueMicrotask(showRequired);
  }
  document.addEventListener('arena:authenticated',event=>authenticated(event.detail?.user));
  if(window.ArenaCurrentUser)authenticated(window.ArenaCurrentUser);
})();
