"""Bounded provider probes using fictional data; never print credentials or user conversations."""
import os,json,time,sys,linecache,re,argparse
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from pathlib import Path

def run():
    parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,choices=range(1,5),default=4);args=parser.parse_args()
    from app.arena import xapikey_client as gateway,line_generator as generator
    from app.arena.prompts import DIALOGUE_PROMPT
    from app.arena.practice_catalog import documents,case_variables,render
    from app.arena.phone_apps import case_context
    key,_=gateway.settings('call')
    if not key:print('No call key configured');return
    base=os.getenv('XAPIKEY_BASE_URL','https://api.x-apikey.com/v1').strip().rstrip('/')
    if not base.startswith('https://'):raise ValueError('HTTPS required')
    root=Path(__file__).resolve().parents[2]
    doc=next(d for d in documents(json.loads((root/'data/scenarios/bank.json').read_text(encoding='utf-8'))) if d['id']=='practice-appointment-impostor-1')
    stage=doc['stages'][0];facts=case_variables('model-diagnostic-fictional')
    context={'interaction_mode':'call','scenario_title':doc['title'],'scenario_kind':doc['scenario_kind'],
      'scenario_family':doc['family'],'persona':doc['persona'],'user_context':render(doc['user_context'],facts),
      'objective':stage['objective'],'requested_action':stage['requested_action'],'sample_line':render(stage['opening_line'],facts),
      'case_facts':facts,'caller_line':'Alo?','player_text':'Anh gọi về việc gì vậy?',
      'conversation_ending':False,'phone_ui':True,'available_messages':[],'recent_turns':[],'phone_app_checks':{}}
    context.update(case_context({'family':doc['family'],'payload':doc},facts))
    print(json.dumps({'location':'Run on the actual host being diagnosed','per_model_timeout':os.getenv('XAPIKEY_MODEL_TIMEOUT_SECONDS','6'),'total_timeout':os.getenv('XAPIKEY_TIMEOUT_SECONDS','15')},ensure_ascii=False))
    def probe(model):
        results=[]
        for label,prompt,data in [('simple','Return only JSON {"line":"Xin chào."}.',{}),('dialogue',DIALOGUE_PROMPT,context)]:
            started=time.monotonic();result={'model':model,'test':label}
            payload={'model':model,'messages':[{'role':'system','content':prompt},{'role':'user','content':json.dumps(data,ensure_ascii=False)}],'temperature':0,'max_tokens':400}
            request=Request(base+'/chat/completions',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json','User-Agent':'ScamArena/1.0'},method='POST')
            try:
                with urlopen(request,timeout=20) as response:
                    result['http']=response.status;body=json.loads(response.read().decode('utf-8'))
                choice=(body.get('choices') or [{}])[0];message=choice.get('message') or {}
                result.update(finish_reason=choice.get('finish_reason'),content_type=type(message.get('content')).__name__,content_length=len(message.get('content') or ''),reasoning_length=len(message.get('reasoning_content') or ''))
                parsed=gateway._parse(body);result['json_keys']=list(parsed)
                line=parsed.get('line');result['line_length']=len(line) if isinstance(line,str) else None
                if isinstance(line,str):
                    result['contains_demo_reference']=facts['reference'] in line
                    result['other_long_number']=bool(re.search(r'\d{4,}',line.replace(facts['reference'],'')))
                    result['contains_link_or_email']=bool(re.search(r'https?://|www\.|[\w.+-]+@[\w.-]+',line,re.I))
                rejected=[]
                def trace(frame,event,arg):
                    if frame.f_code is generator.validate_line.__code__ and event=='return' and arg is None:
                        rejected.append({'line':frame.f_lineno,'check':linecache.getline(frame.f_code.co_filename,frame.f_lineno).strip()})
                    return trace
                sys.settrace(trace)
                try:valid=generator.validate_line(line,data.get('player_text',''),data if label=='dialogue' else None)
                finally:sys.settrace(None)
                result.update(valid=bool(valid),rejected_by=rejected)
            except HTTPError as exc:result.update(error='HTTPError',http=exc.code)
            except Exception as exc:
                result['error']=type(exc).__name__
                if isinstance(exc,ValueError) and str(exc) in {'empty_response','invalid_json'}:result['reason']=str(exc)
            result['seconds']=round(time.monotonic()-started,3);results.append(result)
        return results
    with ThreadPoolExecutor(max_workers=2) as pool:
        for results in pool.map(probe,gateway.model_order('call')[:args.limit]):
            for result in results:print(json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':run()
