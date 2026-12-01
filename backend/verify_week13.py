"""Run isolated API tests; never touches your demo database."""
import os, tempfile, shutil, subprocess, sys, time, json, urllib.request, urllib.error
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    script=Path(tmp)/'server.py'; shutil.copyfile(Path(__file__).with_name('server.py'),script)
    env=dict(os.environ); env.pop('TLS_CERT',None); env.pop('TLS_KEY',None)
    for role in ('STUDENT','COORDINATOR','REVIEWER','ADMIN'): env['P27_'+role+'_PASSWORD']='isolated-test-only'
    # Separate port so the student's running demo is not affected.
    script.write_text(script.read_text().replace('8097','18097'))
    proc=subprocess.Popen([sys.executable,str(script)],env=env,stdout=subprocess.DEVNULL)
    def call(path,method='GET',data=None,token=None):
        headers={'Content-Type':'application/json'}
        if token: headers['Authorization']='Bearer '+token
        req=urllib.request.Request('http://127.0.0.1:18097'+path,data=json.dumps(data).encode() if data is not None else None,headers=headers,method=method)
        try:
            with urllib.request.urlopen(req,timeout=5) as r: return r.status,json.load(r)
        except urllib.error.HTTPError as e: return e.code,json.load(e)
    def check(name,actual,expected):
        assert actual==expected,(name,actual,expected)
        print('PASS | '+name+' | '+str(actual),flush=True)
    def login(role,office=''):
        code,body=call('/login','POST',{'role':role,'office':office,'password':'isolated-test-only'}); assert code==200; return body['token']
    try:
        for _ in range(40):
            try:
                if call('/health')[0]==200: break
            except OSError: time.sleep(.1)
        student=login('student'); admin=login('admin'); coord=login('coordinator','Academic Office')
        check('health',call('/health')[0],200)
        check('empty state',call('/feedback',token=student)[1],[])
        check('invalid category',call('/feedback','POST',{'category':'Unknown','message':'Test record'},student)[0],400)
        check('unauthorized request',call('/feedback')[0],401)
        ids=[]
        for category,mode,office in [('Academic','normal','Academic Office'),('Facilities','transient','Facilities Office'),('Services','permanent','Student Services')]:
            code,body=call('/feedback','POST',{'category':category,'message':'Fictional '+mode+' feedback','mode':mode},student); check(mode+' routing',(code,body['office']),(201,office)); ids.append(body['id'])
        check('student cannot acknowledge',call('/feedback/'+str(ids[0]),'PATCH',{'status':'acknowledged'},student)[0],403)
        for _ in range(3): check('worker run',call('/worker/run','POST',{},admin)[0],200)
        rows={r['id']:r for r in call('/feedback',token=admin)[1]}
        for i,state,n in zip(ids,['delivered','delivered','manual_review'],[1,2,3]): check('delivery '+str(i),(rows[i]['delivery'],rows[i]['attempts']),(state,n))
        for status in ['acknowledged','responded','closed']: check('transition '+status,call('/feedback/'+str(ids[0]),'PATCH',{'status':status,'response':'Fictional response recorded'},coord)[0],200)
        check('summary total',call('/summary',token=admin)[1]['total'],3)
        events=[r['event'] for r in call('/logs',token=admin)[1]]
        check('recovery event','delivery_delivered_attempt_2' in events,True)
        check('manual review event','delivery_manual_review_attempt_3' in events,True)
        print('Completed isolated Week 13 API checks. Browser, aging and personal evidence must be verified separately.')
    finally:
        proc.terminate(); proc.wait(timeout=5)
