"""Local demo REST server, standard library only. Do not expose to public internet."""
import argparse, contextlib, hashlib, hmac, json, math, os, re, secrets, sqlite3, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

NOW = lambda: int(time.time()*1000)
DB = os.environ.get('COLDCHAIN_DB', os.path.join(os.path.dirname(__file__), 'coldchain_bc20.db'))
DEVICE_KEY = os.environ.get('COLDCHAIN_DEVICE_KEY', 'demo-device-key')
USER = os.environ.get('COLDCHAIN_USER', 'admin')
PASSWORD = os.environ.get('COLDCHAIN_PASSWORD', 'coldchain123')
OFFLINE_MS = int(os.environ.get('COLDCHAIN_OFFLINE_MS', '30000'))
LOCK = threading.RLock()
ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,48}$')

@contextlib.contextmanager
def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c: yield c
    finally: c.close()

def init():
    with db() as c:
        c.executescript('''PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY, last_seen INTEGER NOT NULL, sample_time INTEGER NOT NULL DEFAULT 0, temperature REAL, humidity REAL, latitude REAL, longitude REAL, packet_id INTEGER, temp_min REAL DEFAULT 2, temp_max REAL DEFAULT 8, hum_min REAL DEFAULT 40, hum_max REAL DEFAULT 80);
        CREATE TABLE IF NOT EXISTS readings(device_id TEXT NOT NULL, message_id TEXT NOT NULL, sample_time INTEGER NOT NULL, received_at INTEGER NOT NULL, temperature REAL NOT NULL, humidity REAL NOT NULL, latitude REAL, longitude REAL, packet_id INTEGER, PRIMARY KEY(device_id,message_id));
        CREATE INDEX IF NOT EXISTS readings_time ON readings(device_id,sample_time DESC);
        CREATE TABLE IF NOT EXISTS alarms(id INTEGER PRIMARY KEY, device_id TEXT NOT NULL, kind TEXT NOT NULL, opened_at INTEGER NOT NULL, closed_at INTEGER, acknowledged INTEGER NOT NULL DEFAULT 0, detail TEXT NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS one_active ON alarms(device_id,kind) WHERE closed_at IS NULL;
        CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, expires INTEGER NOT NULL);''')

def alarm(c, dev, kind, active, detail, now):
    if active:
        c.execute('INSERT OR IGNORE INTO alarms(device_id,kind,opened_at,detail) VALUES(?,?,?,?)',(dev,kind,now,detail))
        c.execute('UPDATE alarms SET detail=? WHERE device_id=? AND kind=? AND closed_at IS NULL',(detail,dev,kind))
    else: c.execute('UPDATE alarms SET closed_at=? WHERE device_id=? AND kind=? AND closed_at IS NULL',(now,dev,kind))

def evaluate(c,d,now):
    offline = now-d['last_seen']>OFFLINE_MS
    alarm(c,d['id'],'offline',offline,'超过设定时间未收到新消息',now)
    if d['temperature'] is None or offline: return
    t,h=d['temperature'],d['humidity']
    # Historical backfill must not trigger a current environment warning.
    if now-d['sample_time']>OFFLINE_MS: return
    for kind,v,lo,hi,margin,unit in [('temperature',t,d['temp_min'],d['temp_max'],.5,'°C'),('humidity',h,d['hum_min'],d['hum_max'],2,'%')]:
        active=c.execute('SELECT 1 FROM alarms WHERE device_id=? AND kind=? AND closed_at IS NULL',(d['id'],kind)).fetchone() is not None
        # Hysteresis on recovery; clamp margin for narrow intervals.
        m=min(margin,(hi-lo)/4)
        abnormal=not (lo+m<=v<=hi-m) if active else not (lo<=v<=hi)
        alarm(c,d['id'],kind,abnormal,f'{v:.1f}{unit}；范围 {lo:g}~{hi:g}',now)

def refresh(c):
    now=NOW()
    for d in c.execute('SELECT * FROM devices').fetchall(): evaluate(c,d,now)

def ingest(p):
    dev=p.get('device_id'); mid=p.get('message_id'); ts=p.get('sample_time'); t=p.get('temperature'); h=p.get('humidity')
    if not isinstance(dev,str) or not ID_RE.fullmatch(dev) or not isinstance(mid,str) or not 1<=len(mid)<=100: raise ValueError('invalid device_id/message_id')
    lat=p.get('latitude'); lon=p.get('longitude'); seq=p.get('packet_id')
    if (lat is None)!=(lon is None) or (lat is not None and (type(lat) not in (int,float) or type(lon) not in (int,float) or not -90<=lat<=90 or not -180<=lon<=180)): raise ValueError('invalid coordinates')
    if seq is not None and (type(seq) is not int or not 0<=seq<=4294967295): raise ValueError('invalid packet_id')
    now=NOW()
    if type(ts) is not int or ts<946684800000 or ts>now+60000: raise ValueError('invalid sample_time (UTC epoch ms)')
    if type(t) not in (int,float) or type(h) not in (int,float) or not math.isfinite(t) or not math.isfinite(h) or not -80<=t<=100 or not 0<=h<=100: raise ValueError('invalid sensor data')
    with LOCK, db() as c:
        c.execute('INSERT OR IGNORE INTO devices(id,last_seen) VALUES(?,?)',(dev,now))
        changed=c.execute('INSERT OR IGNORE INTO readings(device_id,message_id,sample_time,received_at,temperature,humidity,latitude,longitude,packet_id) VALUES(?,?,?,?,?,?,?,?,?)',(dev,mid,ts,now,t,h,lat,lon,seq)).rowcount
        if changed:
            c.execute('UPDATE devices SET last_seen=? WHERE id=?',(now,dev))
            c.execute('UPDATE devices SET sample_time=?,temperature=?,humidity=?,latitude=?,longitude=?,packet_id=? WHERE id=? AND sample_time<=?',(ts,t,h,lat,lon,seq,dev,ts))
            evaluate(c,c.execute('SELECT * FROM devices WHERE id=?',(dev,)).fetchone(),now)
        else:
            existing=c.execute('SELECT * FROM readings WHERE device_id=? AND message_id=?',(dev,mid)).fetchone()
            if (existing['sample_time'],existing['temperature'],existing['humidity'],existing['latitude'],existing['longitude'],existing['packet_id'])!=(ts,t,h,lat,lon,seq): raise ValueError('message_id reused with different payload')
    return {'ok':True,'device_id':dev,'message_id':mid,'duplicate':not bool(changed)}

def devices(c):
    now=NOW(); result=[]
    for row in c.execute('SELECT * FROM devices ORDER BY id'):
        d=dict(row); d['online']=now-d['last_seen']<=OFFLINE_MS; d['stale']=now-d['sample_time']>OFFLINE_MS; result.append(d)
    return result

def digest(token): return hashlib.sha256(token.encode()).hexdigest()

class Handler(BaseHTTPRequestHandler):
    def answer(self,status,p):
        b=json.dumps(p,ensure_ascii=False,allow_nan=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<=65536: raise ValueError('invalid body size')
        p=json.loads(self.rfile.read(n));
        if not isinstance(p,dict): raise ValueError('JSON object required')
        return p
    def authorized(self,c):
        a=self.headers.get('Authorization',''); return a.startswith('Bearer ') and c.execute('SELECT 1 FROM sessions WHERE token_hash=? AND expires>?',(digest(a[7:]),NOW())).fetchone() is not None
    def route(self):
        u=urlparse(self.path); path=u.path.rstrip('/'); m=self.command
        if m=='GET' and path=='/health': return 200,{'ok':True}
        if m=='POST' and path=='/api/ingest':
            if not hmac.compare_digest(self.headers.get('X-Device-Key','').encode(),DEVICE_KEY.encode()): return 401,{'error':'invalid device key'}
            return 200,ingest(self.body())
        if m=='POST' and path=='/api/login':
            p=self.body()
            if p.get('username')!=USER or not hmac.compare_digest(str(p.get('password','')).encode(),PASSWORD.encode()): return 401,{'error':'invalid credentials'}
            token=secrets.token_urlsafe(32)
            with LOCK,db() as c:
                c.execute('DELETE FROM sessions WHERE expires<=?',(NOW(),)); c.execute('INSERT INTO sessions VALUES(?,?)',(digest(token),NOW()+86400000))
            return 200,{'token':token}
        with LOCK,db() as c:
            if not self.authorized(c): return 401,{'error':'login required'}
            refresh(c)
            if m=='POST' and path=='/api/logout':
                c.execute('DELETE FROM sessions WHERE token_hash=?',(digest(self.headers['Authorization'][7:]),)); return 200,{'ok':True}
            if m=='GET' and path=='/api/devices': return 200,devices(c)
            if m=='GET' and path=='/api/alarms': return 200,[dict(x) for x in c.execute('SELECT * FROM alarms ORDER BY id DESC LIMIT 200')]
            if m=='GET' and path=='/api/dashboard': return 200,{'devices':devices(c),'alarms':[dict(x) for x in c.execute('SELECT * FROM alarms ORDER BY id DESC LIMIT 200')],'server_time':NOW()}
            r=re.fullmatch(r'/api/devices/([A-Za-z0-9_-]+)/(history|threshold)',path)
            if r:
                dev,action=r.groups()
                if not c.execute('SELECT 1 FROM devices WHERE id=?',(dev,)).fetchone(): return 404,{'error':'device not found'}
                if m=='GET' and action=='history':
                    lim=max(1,min(500,int(parse_qs(u.query).get('limit',['100'])[0])))
                    return 200,[dict(x) for x in c.execute('SELECT * FROM readings WHERE device_id=? ORDER BY sample_time DESC LIMIT ?',(dev,lim))]
                if m=='PUT' and action=='threshold':
                    p=self.body(); vals=[p.get(k) for k in ('temp_min','temp_max','hum_min','hum_max')]
                    if any(type(v) not in (int,float) or not math.isfinite(v) for v in vals) or not(-80<=vals[0]<vals[1]<=100 and 0<=vals[2]<vals[3]<=100): raise ValueError('invalid thresholds')
                    c.execute('UPDATE devices SET temp_min=?,temp_max=?,hum_min=?,hum_max=? WHERE id=?',(*vals,dev)); refresh(c); return 200,{'ok':True}
            r=re.fullmatch(r'/api/alarms/(\d+)/ack',path)
            if m=='PUT' and r:
                n=c.execute('UPDATE alarms SET acknowledged=1 WHERE id=?',(int(r[1]),)).rowcount; return (200,{'ok':True}) if n else (404,{'error':'alarm not found'})
        return 404,{'error':'not found'}
    def dispatch(self):
        try: status,p=self.route()
        except (ValueError,TypeError,OverflowError,UnicodeError) as e: status,p=400,{'error':str(e)}
        except Exception as e: print('server error:',repr(e),flush=True); status,p=500,{'error':'internal error'}
        try: self.answer(status,p)
        except (BrokenPipeError,ConnectionResetError): pass
    do_GET=do_POST=do_PUT=dispatch

def offline_worker():
    while True:
        time.sleep(2)
        try:
            with LOCK,db() as c: refresh(c)
        except Exception as e: print('offline check:',e,flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--host',default='0.0.0.0'); ap.add_argument('--port',type=int,default=8000); a=ap.parse_args(); init(); threading.Thread(target=offline_worker,daemon=True).start(); print(f'ColdChain API http://{a.host}:{a.port}',flush=True); ThreadingHTTPServer((a.host,a.port),Handler).serve_forever()
