const {test}=require('node:test');
const assert=require('node:assert/strict');
const {Recorder,summarize,percentile}=require('../static/js/measurement-core.js');
test('normal and logged-out users never mount the admin panel or read saved reports',()=>{
 const vm=require('node:vm'),fs=require('node:fs');
 const source=fs.readFileSync(require.resolve('../static/js/admin-measurement.js'),'utf8');
 for(const user of [undefined,{role:'user',username:'learner'}]){
  const context={window:{ArenaCurrentUser:user},document:{addEventListener(){}},
   localStorage:{getItem(){throw Error('Must not read report');}}};
  vm.runInNewContext(source,context);
  assert.ok(context.window.ArenaMeasurement);
 }
});
test('counts failures and cancellations separately; does not mix timing origins',()=>{
 const r=new Recorder();r.start('Wi-Fi');
 r.complete(r.begin(),'success',{total_ms:1000,vad_ms:200});
 r.complete(r.begin(),'success',{total_ms:3000,vad_ms:200});
 r.complete(r.begin(),'success',{total_ms:9000});
 r.complete(r.begin(),'failed',{}, {failure_stage:'stt'});
 r.complete(r.begin(),'greeting',{total_ms:20});
 r.begin();r.stop();
 const s=r.export().summary;
 assert.equal(s.attempts,4);assert.equal(s.success_rate,.75);assert.equal(s.cancelled,1);assert.equal(s.greeting,1);
 assert.deepEqual(s.groups.estimated_speech_end,{n:2,p50_ms:2000,p95_ms:2900});
 assert.equal(s.groups.capture_finalized.p50_ms,9000);
});
test('first playback is recorded once, late callbacks and previous runs cannot alter reports',()=>{
 const r=new Recorder();r.start();const row=r.begin();
 assert.equal(r.complete(row,'success',{total_ms:500}),true);
 assert.equal(r.complete(row,'failed'),false);
 r.start();assert.equal(r.complete(row,'success',{total_ms:99}),false);
 const pending=r.begin();r.stop();assert.equal(r.complete(pending,'success',{total_ms:88}),false);
 assert.equal(r.begin(),null);
});
test('exports only whitelisted measurements, never text or session identifiers',()=>{
 const r=new Recorder();r.start();r.complete(r.begin(),'success',{
  total_ms:500,reply_ms:NaN,stt_ms:-3,text:'PRIVATE',session_id:'SECRET'
 },{source:'llm',text:'PRIVATE',api_key:'SECRET',transport:'websocket'});
 const text=JSON.stringify(r.export());assert.doesNotMatch(text,/PRIVATE|SECRET/);
 assert.equal(r.data.rows[0].stt_ms,null);assert.equal(r.data.rows[0].reply_ms,null);
 assert.match(r.csv(),/total_ms/);assert.doesNotMatch(r.csv(),/PRIVATE|SECRET/);
});
test('missing playback timing cannot become a false success, and samples are bounded',()=>{
 const r=new Recorder();r.start();r.complete(r.begin(),'success',{});
 assert.equal(r.export().summary.failed,1);
 for(let i=0;i<1005;i++)r.begin();assert.equal(r.data.rows.length,1000);
 assert.equal(percentile([],.95),null);assert.equal(percentile([300,100,200],.5),200);
});
