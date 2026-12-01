"""Local learning prototype: controlled data only. Not production ready."""
import json, time, os, sqlite3, secrets, hashlib, threading, ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
DB=Path(__file__).with_name('feedback.db')
ROUTES={'Academic':'Academic Office','Facilities':'Facilities Office','Services':'Student Services'}
LOCK=threading.RLock(); sessions={}
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY, owner TEXT, category TEXT, message TEXT, office TEXT, status TEXT, response TEXT DEFAULT "", created REAL, reminded INTEGER DEFAULT 0, escalated INTEGER DEFAULT 0, mode TEXT, attempts INTEGER DEFAULT 0, delivery TEXT DEFAULT "pending"); CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, feedback_id INTEGER, event TEXT, at REAL);')
def log(c,i,event): c.execute('INSERT INTO logs(feedback_id,event,at) VALUES(?,?,?)',(i,event,time.time()))
def worker():
 with LOCK,db() as c:
  for r in c.execute('SELECT * FROM feedback').fetchall():
   i=r['id']; n=r['attempts']+1
   if r['delivery']=='pending':
    state='delivered' if r['mode']=='normal' or (r['mode']=='transient' and n>=2) else ('manual_review' if n>=3 else 'pending')
    c.execute('UPDATE feedback SET attempts=?,delivery=? WHERE id=?',(n,state,i)); log(c,i,'delivery_'+state+'_attempt_'+str(n))
   if r['status'] not in ('responded','closed'):
    age=time.time()-r['created']
    if age>=30 and not r['reminded']:
     c.execute('UPDATE feedback SET reminded=1 WHERE id=?',(i,)); log(c,i,'response_reminder')
    if age>=60 and not r['escalated']:
     c.execute('UPDATE feedback SET escalated=1 WHERE id=?',(i,)); log(c,i,'unresolved_escalation')
def loop():
 while True:
  time.sleep(5)
  try: worker()
  except Exception: print('worker error',flush=True)
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args): pass
 def send(self,status,data):
  b=json.dumps(data).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.send_header('Access-Control-Allow-Origin',os.getenv('WEB_ORIGIN','http://localhost:7357')); self.send_header('Access-Control-Allow-Headers','Content-Type, Authorization'); self.send_header('Access-Control-Allow-Methods','GET, POST, PATCH, OPTIONS'); self.end_headers(); self.wfile.write(b)
 def do_OPTIONS(self): self.send(200,{})
 def do_GET(self): self.handle_api()
 def do_POST(self): self.handle_api()
 def do_PATCH(self): self.handle_api()
 def handle_api(self):
  try:
   p=self.path.split('?')[0]; method=self.command; data={}
   if method in ('POST','PATCH'):
    length=int(self.headers.get('Content-Length','0'))
    if length>8192: return self.send(413,{'error':'Body too large'})
    data=json.loads(self.rfile.read(length) or b'{}')
    if not isinstance(data,dict): return self.send(400,{'error':'Object required'})
   if p=='/health': return self.send(200,{'ok':True,'build':'P27-learning-v1','worker_interval_seconds':5})
   if p=='/login' and method=='POST':
    role=data.get('role'); password=os.getenv('P27_'+str(role).upper()+'_PASSWORD'); office=data.get('office','')
    if role not in ('student','coordinator','reviewer','admin') or not password or not secrets.compare_digest(str(data.get('password','')),password): return self.send(401,{'error':'Invalid credentials'})
    if role in ('coordinator','reviewer') and office not in ROUTES.values(): return self.send(400,{'error':'Choose office'})
    token=secrets.token_urlsafe(32); sessions[token]=(role,office,time.time()+1800); return self.send(200,{'token':token})
   s=sessions.get(self.headers.get('Authorization','').removeprefix('Bearer '))
   if not s or s[2]<time.time(): return self.send(401,{'error':'Sign in required'})
   role,office,_=s
   with LOCK,db() as c:
    rows=[dict(r) for r in c.execute('SELECT * FROM feedback ORDER BY id DESC') if role=='admin' or (role=='student' and r['owner']=='demo-student') or (role in ('reviewer','coordinator') and r['office']==office)]
    if p=='/feedback' and method=='GET': return self.send(200,rows)
    if p=='/feedback' and method=='POST':
     if role!='student': return self.send(403,{'error':'Student only'})
     cat=data.get('category'); msg=str(data.get('message','')).strip(); mode=data.get('mode','normal')
     if cat not in ROUTES or not 5<=len(msg)<=500 or mode not in ('normal','transient','permanent'): return self.send(400,{'error':'Invalid category, message (5–500 chars), or mode'})
     i=c.execute('INSERT INTO feedback(owner,category,message,office,status,created,mode) VALUES(?,?,?,?,?,?,?)',('demo-student',cat,msg,ROUTES[cat],'routed',time.time(),mode)).lastrowid; log(c,i,'classified_and_routed'); return self.send(201,{'id':i,'office':ROUTES[cat]})
    if p.startswith('/feedback/') and method=='PATCH':
     i=int(p.split('/')[-1]); r=next((x for x in rows if x['id']==i),None)
     if not r or role not in ('admin','coordinator','reviewer'): return self.send(403,{'error':'Not authorized'})
     target=data.get('status'); allowed={'routed':'acknowledged','acknowledged':'responded','responded':'closed'}
     if allowed.get(r['status'])!=target: return self.send(409,{'error':'Invalid transition'})
     response=str(data.get('response','')).strip()
     if target=='responded' and not 5<=len(response)<=500: return self.send(400,{'error':'Response must contain 5–500 characters'})
     c.execute('UPDATE feedback SET status=?,response=? WHERE id=?',(target,response if target=='responded' else r['response'],i)); log(c,i,target); return self.send(200,{'status':target})
    if p=='/summary': return self.send(200,{'total':len(rows),'by_category':{k:sum(r['category']==k for r in rows) for k in ROUTES},'escalated':sum(r['escalated'] for r in rows)})
    if p=='/logs' and role=='admin': return self.send(200,[dict(r) for r in c.execute('SELECT * FROM logs ORDER BY id DESC LIMIT 100')])
    if p=='/worker/run' and method=='POST' and role=='admin': worker(); return self.send(200,{'ok':True})
   return self.send(404,{'error':'Route not found'})
  except (ValueError,TypeError): self.send(400,{'error':'Invalid request'})
  except Exception: self.send(500,{'error':'Server error'})
if __name__=='__main__':
 server=ThreadingHTTPServer(('127.0.0.1',8097),Handler)
 if os.getenv('TLS_CERT') and os.getenv('TLS_KEY'):
  ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(os.environ['TLS_CERT'],os.environ['TLS_KEY']); server.socket=ctx.wrap_socket(server.socket,server_side=True)
 threading.Thread(target=loop,daemon=True).start(); print('P27 backend listening on port 8097',flush=True); server.serve_forever()
