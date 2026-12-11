#!/usr/bin/env python3
"""Private-code party server. Single process; transient rooms; trusted friends only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, time, threading, secrets, os, argparse, re, math
ROOT=Path(__file__).resolve().parent
HTML=(ROOT/'index.html').read_bytes()
rooms={}; lock=threading.Lock(); alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'

def prune():
    now=time.monotonic()
    for code,r in list(rooms.items()):
        for pid,p in list(r['players'].items()):
            if now-p['seen']>45: del r['players'][pid]
        if not r['players'] or now-r['updated']>3600: del rooms[code]

def host(r):
    ps=r['players']
    if r['started']:
        return next((i for i,p in ps.items() if not p['state'] or p['state'].get('alive',True)),next(iter(ps),''))
    return next(iter(ps),'')

def lobby(code,r,pid):
    return {'id':pid,'room':code,'seed':r['seed'],'host':host(r),'started':r['started'],'players':[{'id':i,'name':p['name'],'ready':p['ready']} for i,p in r['players'].items()]}

def number(v,lo=-1000,hi=1000):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and lo<=v<=hi

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup();self.connection.settimeout(12)
    def log_message(self,fmt,*args):
        if not self.path.startswith('/api/'): super().log_message(fmt,*args)
    def send(self,status,data,mime):
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();
        if self.command!='HEAD':self.wfile.write(data)
    def reply(self,status,data): self.send(status,json.dumps(data,separators=(',',':'),allow_nan=False).encode(),'application/json')
    def do_HEAD(self):self.do_GET()
    def do_GET(self):
        path=self.path.split('?')[0]
        if path in ('/','/index.html'):self.send(200,HTML,'text/html; charset=utf-8')
        elif path=='/health':self.reply(200,{'ok':True,'version':'0.6'})
        else:self.reply(404,{'error':'Not found'})
    def do_POST(self):
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<100000:return self.reply(400,{'error':'Invalid request size'})
            d=json.loads(self.rfile.read(n),parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
            if not isinstance(d,dict):raise ValueError()
            code=str(d.get('room','')).upper().strip();path=self.path
            with lock:
                prune();now=time.monotonic()
                if path=='/api/create':
                    if len(rooms)>=100:return self.reply(503,{'error':'Server is full. Try again later.'})
                    while True:
                        code=''.join(secrets.choice(alphabet) for _ in range(6))
                        if code not in rooms:break
                    rooms[code]={'seed':secrets.randbelow(2**31),'players':{},'events':[],'world':None,'taken':set(),'seen_events':set(),'started':False,'updated':now}
                r=rooms.get(code)
                if not r:return self.reply(404,{'error':'Party not found or expired.'})
                ps=r['players'];pid=d.get('id');p=ps.get(pid);p=p if p and isinstance(d.get('token'),str) and secrets.compare_digest(p['token'],d['token']) else None
                if path in ('/api/create','/api/join'):
                    if r['started']:return self.reply(409,{'error':'Game already started. Create a new party.'})
                    if len(ps)>=4:return self.reply(409,{'error':'Party full (4 players).'})
                    pid=secrets.token_hex(8);token=secrets.token_urlsafe(24);ps[pid]={'token':token,'name':str(d.get('name','EMPLOYEE')).strip()[:18] or 'EMPLOYEE','seen':now,'state':None,'ready':False}
                    r['updated']=now;return self.reply(200,{**lobby(code,r,pid),'token':token})
                if not p:return self.reply(403,{'error':'Session expired. Join a new party.'})
                p['seen']=now;r['updated']=now
                if path=='/api/leave':
                    del ps[pid];return self.reply(200,{'ok':True})
                if path=='/api/lobby':return self.reply(200,lobby(code,r,pid))
                if path=='/api/ready':
                    if not r['started']:p['ready']=d.get('ready') is True
                    return self.reply(200,lobby(code,r,pid))
                if path=='/api/start':
                    if pid!=host(r):return self.reply(403,{'error':'Only the host can start.'})
                    if len(ps)<2 or not all(q['ready'] for q in ps.values()):return self.reply(409,{'error':'At least two players must be ready.'})
                    r['started']=True;return self.reply(200,lobby(code,r,pid))
                if path!='/api/sync':return self.reply(404,{'error':'Not found'})
                if not r['started']:return self.reply(409,{'error':'Waiting for host.'})
                state=d.get('player');
                if not isinstance(state,dict) or not all(number(state.get(k)) for k in ('x','z','yaw')):raise ValueError()
                p['state']={k:state[k] for k in ('x','z','yaw')};p['state'].update({k:state.get(k) is True for k in ('walk','spray','alive')})
                if pid==host(r) and isinstance(d.get('world'),dict):
                    w=d['world'];ce=w.get('cExe');em=w.get('employees');
                    if (ce is None or isinstance(ce,dict) and all(number(ce.get(k)) for k in ('x','z'))) and isinstance(em,list) and len(em)<=10 and all(isinstance(a,dict) and all(number(a.get(k)) for k in ('x','z','ang')) for a in em):r['world']={'cExe':ce,'employees':em}
                types={'key','fuse','cable','badge','bandage','medkit','battery','antivirus','refill','extinguisher'}
                for e in d.get('events',[])[:50]:
                    if not isinstance(e,dict) or len(r['events'])>=10000:continue
                    k=e.get('kind');eid=e.get('eventId');item=e.get('id');t=e.get('type')
                    if not isinstance(eid,str) or not eid.startswith(pid+'-') or len(eid)>100 or eid in r['seen_events']:continue
                    if k=='pickup' and isinstance(item,str) and len(item)<100 and t in types:
                        if item in r['taken']:e={'kind':'pickup_rejected','id':item,'type':t}
                        else:r['taken'].add(item);e={'kind':k,'id':item,'type':t}
                    elif k=='door' and isinstance(item,int) and 0<=item<100:e={'kind':k,'id':item,'open':e.get('open') is True}
                    elif k=='progress' and isinstance(e.get('progress'),dict):e={'kind':k,'progress':{a:b is True for a,b in e['progress'].items() if a in ('key','power','cable','terminal','badge')}}
                    elif k=='spawn' and isinstance(e.get('item'),dict):
                        a=e['item'];
                        if a.get('type') not in types or not isinstance(a.get('id'),str) or len(a['id'])>=100 or not all(number(a.get(j)) for j in ('x','z','t')):continue
                        e={'kind':k,'item':{j:a[j] for j in ('id','type','x','z','t')}};e['item']['taken']=False
                        if a['type']=='extinguisher':e['item']['charge']=a.get('charge') if number(a.get('charge'),0,100) else 0
                    elif k=='give' and e.get('to') in ps and t in types:e={'kind':k,'to':e['to'],'type':t}
                    else:continue
                    r['seen_events'].add(eid);r['events'].append({**e,'from':pid,'seq':len(r['events'])+1})
                cursor=max(0,int(d.get('cursor',0)));peers=[{**q['state'],'id':i,'name':q['name']} for i,q in ps.items() if i!=pid and q['state'] is not None]
                return self.reply(200,{'host':host(r),'peers':peers,'world':r['world'],'events':r['events'][cursor:cursor+200]})
        except (BrokenPipeError,ConnectionResetError,TimeoutError):pass
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError):self.reply(400,{'error':'Invalid request.'})

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--port',type=int,default=int(os.environ.get('PORT','8765')));a.add_argument('--bind',default='0.0.0.0');args=a.parse_args()
    print(f'NULL ONLINE / port {args.port}',flush=True);ThreadingHTTPServer((args.bind,args.port),Handler).serve_forever()
