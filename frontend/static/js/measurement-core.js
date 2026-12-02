/* Local measurement only: no transcript, audio, credentials or session identifiers. */
(function(root) {
  'use strict';
  const fields=['vad_ms','encode_ms','stt_ms','stt_server_ms','reply_ms','tts_ms','tts_server_ms','play_ms','total_ms'];
  const number=value=>Number.isFinite(value)&&value>=0?Math.round(value):null;
  const allowed=(value,choices)=>choices.includes(value)?value:null;
  function percentile(values,q) {
    if(!values.length)return null;
    const sorted=[...values].sort((a,b)=>a-b),index=(sorted.length-1)*q,low=Math.floor(index);
    return Math.round(sorted[low]+(sorted[Math.ceil(index)]-sorted[low])*(index-low));
  }
  function summarize(rows) {
    const counted=rows.filter(r=>['success','failed'].includes(r.status));
    const groups={};
    for(const row of rows.filter(r=>r.status==='success')) {
      const key=row.origin;
      (groups[key]??=[]).push(row);
    }
    return {attempts:counted.length,success:counted.filter(r=>r.status==='success').length,
      failed:counted.filter(r=>r.status==='failed').length,cancelled:rows.filter(r=>r.status==='cancelled').length,
      greeting:rows.filter(r=>r.status==='greeting').length,pending:rows.filter(r=>r.status==='pending').length,
      success_rate:counted.length?counted.filter(r=>r.status==='success').length/counted.length:null,
      groups:Object.fromEntries(Object.entries(groups).map(([key,items])=>[key,{n:items.length,
        p50_ms:percentile(items.map(r=>r.total_ms).filter(Number.isFinite),.5),
        p95_ms:percentile(items.map(r=>r.total_ms).filter(Number.isFinite),.95)}]))};
  }
  class Recorder {
    constructor(data=null){this.data=data;}
    start(note='') {
      this.data={version:1,started_at:new Date().toISOString(),ended_at:null,note:String(note).slice(0,300),
        definition:'Voice capture to first reply playback; end-of-speech estimate only when VAD timing is available.',
        denominator:'success + failed; greetings, cancellations and pending attempts reported separately.',
        rows:[]};
    }
    begin() {
      if(!this.data||this.data.ended_at)return null;
      if(this.data.rows.length>=1000){this.stop();return null;}
      const row={id:this.data.rows.length+1,at:new Date().toISOString(),status:'pending'};
      this.data.rows.push(row);return row;
    }
    complete(row,status,timing={},metadata={}) {
      if(!row||!this.data?.rows.includes(row)||row.status!=='pending')return false;
      if(!['success','failed','cancelled','greeting'].includes(status))return false;
      if(status==='success'&&number(timing.total_ms)===null)status='failed';
      Object.assign(row,Object.fromEntries(fields.map(key=>[key,number(timing[key])])),{
        status,origin:number(timing.vad_ms)!==null?'estimated_speech_end':'capture_finalized',
        source:allowed(metadata.source,['fixed','llm','cache_exact','cache_semantic','cache_pool']),
        transport:allowed(metadata.transport,['websocket','rest_fallback','rest']),
        failure_stage:allowed(metadata.failure_stage,['stt','dialogue','audio']),
        stt_engine:allowed(metadata.stt_engine,['Deepgram','Whisper','Faster-Whisper'])});
      return true;
    }
    stop() {
      if(!this.data)return;
      for(const row of this.data.rows)if(row.status==='pending')this.complete(row,'cancelled');
      this.data.ended_at=new Date().toISOString();
    }
    export() {return this.data?{...this.data,summary:summarize(this.data.rows)}:null;}
    csv() {
      const columns=['id','at','status','origin','source','transport','stt_engine','failure_stage',...fields];
      const cell=value=>'"'+String(value??'').replaceAll('"','""')+'"';
      return '\ufeff'+[columns.map(cell).join(','),...(this.data?.rows||[]).map(row=>columns.map(key=>cell(row[key])).join(','))].join('\r\n');
    }
  }
  const api={Recorder,summarize,percentile};
  root.MeasurementCore=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
