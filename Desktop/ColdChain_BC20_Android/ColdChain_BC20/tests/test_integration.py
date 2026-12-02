import json, os, pathlib, socket, sys, tempfile, threading, time, unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'))
sys.path.insert(0,str(ROOT/'terminal'))
import server
from bc20_gateway import TCPServer,TCPHandler,Framer,decode
from simulator import frame

class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();server.DB=os.path.join(self.tmp.name,'test.db');server.DEVICE_KEY='test-key';server.USER='admin';server.PASSWORD='test-pass';server.OFFLINE_MS=30000;server.init()
        self.tcp=TCPServer(('127.0.0.1',0),TCPHandler);self.http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.threads=[]
        for obj in [self.tcp,self.http]:
            th=threading.Thread(target=lambda o=obj:o.serve_forever(poll_interval=.01),daemon=True)
            th.start();self.threads.append(th)
        self.base=f'http://127.0.0.1:{self.http.server_address[1]}'
        self.token=self.req('/api/login','POST',{'username':'admin','password':'test-pass'},auth=False)['token']
    def tearDown(self):
        for s in [self.tcp,self.http]:s.shutdown();s.server_close()
        for th in self.threads:th.join()
        self.tmp.cleanup()
    def req(self,path,method='GET',body=None,auth=True):
        h={'Content-Type':'application/json'}
        if auth:h['Authorization']='Bearer '+self.token
        with urlopen(Request(self.base+path,data=None if body is None else json.dumps(body).encode(),headers=h,method=method),timeout=3) as r:return json.load(r)
    def send(self,*chunks):
        with socket.create_connection(self.tcp.server_address,timeout=2) as s:
            for x in chunks:s.sendall(x);time.sleep(.01)
    def packet(self,seq=0,t=4,h=60,lat='34.341568',lon='108.939770',dev='CC_001',key='test-key'):
        return frame(dev,seq,t,h,lat,lon,key)
    def await_count(self,count):
        end=time.monotonic()+2
        while time.monotonic()<end:
            with server.db() as c:
                if c.execute('SELECT count(*) FROM readings').fetchone()[0]==count:return
            time.sleep(.02)
        self.fail('reading count not reached')
    def dashboard(self):return self.req('/api/dashboard')
    def test_framer_fragment_and_merge(self):
        a=self.packet();b=self.packet(1);f=Framer();self.assertEqual(list(f.feed(a[:12])),[]);self.assertEqual(list(f.feed(a[12:]+b)),[a[:-6],b[:-6]])
        with self.assertRaises(ValueError):list(f.feed(b'x'*513))
    def test_tcp_to_android_api(self):
        a=self.packet();self.send(a[:20],a[20:]+self.packet(1,t=5));self.await_count(2)
        d=self.dashboard()['devices'][0];self.assertEqual(d['id'],'CC_001');self.assertEqual(d['temperature'],5);self.assertAlmostEqual(d['latitude'],34.341568);self.assertEqual(d['packet_id'],1);self.assertTrue(d['online'])
        hist=self.req('/api/devices/CC_001/history');self.assertEqual(len(hist),2);self.assertEqual(hist[0]['packet_id'],1)
    def test_no_gps_and_southern_coordinates(self):
        self.send(self.packet(0,lat='-34.5',lon='-108.5'));self.await_count(1);self.assertEqual(self.dashboard()['devices'][0]['longitude'],-108.5)
        self.send(self.packet(1,lat='',lon=''));self.await_count(2);d=self.dashboard()['devices'][0];self.assertIsNone(d['latitude']);self.assertEqual(d['temperature'],4)
    def test_bad_key_bad_sensor_bad_gps(self):
        for p in [self.packet(key='wrong'),self.packet(h=101),self.packet(lat='91'),self.packet(lat='',lon='10'),self.packet(t='nan')]:self.send(p)
        self.send(self.packet());self.await_count(1);self.assertEqual(len(self.dashboard()['devices']),1)
    def test_alarm_ack_recovery(self):
        self.send(self.packet(t=12));self.await_count(1);a=self.dashboard()['alarms'][0];self.assertEqual(a['kind'],'temperature');self.assertIsNone(a['closed_at'])
        self.req(f"/api/alarms/{a['id']}/ack",'PUT',{});self.send(self.packet(1,t=13));self.await_count(2);d=self.dashboard()['alarms'];self.assertEqual(len(d),1);self.assertEqual(d[0]['acknowledged'],1)
        self.send(self.packet(2,t=5));self.await_count(3);self.assertIsNotNone(self.dashboard()['alarms'][0]['closed_at'])
    def test_offline_and_recovery(self):
        self.send(self.packet());self.await_count(1)
        with server.db() as c:c.execute('UPDATE devices SET last_seen=?',(server.NOW()-40000,))
        self.assertFalse(self.dashboard()['devices'][0]['online']);self.assertEqual(self.dashboard()['alarms'][0]['kind'],'offline')
        self.send(self.packet(1));self.await_count(2);self.assertTrue(self.dashboard()['devices'][0]['online']);self.assertIsNotNone(self.dashboard()['alarms'][0]['closed_at'])
    def test_threshold_and_auth(self):
        self.send(self.packet());self.await_count(1);self.req('/api/devices/CC_001/threshold','PUT',{'temp_min':5,'temp_max':8,'hum_min':40,'hum_max':80});self.assertEqual(self.dashboard()['alarms'][0]['kind'],'temperature')
        with self.assertRaises(HTTPError) as e:self.req('/api/dashboard',auth=False)
        self.assertEqual(e.exception.code,401)
        self.req('/api/logout','POST',{})
        with self.assertRaises(HTTPError):self.dashboard()
    def test_reboot_sequence_and_multidevice(self):
        self.send(self.packet(0,t=4));self.await_count(1);self.send(self.packet(0,t=5),self.packet(0,dev='CC_002'));self.await_count(3);self.assertEqual(len(self.dashboard()['devices']),2);self.assertEqual(len(self.req('/api/devices/CC_001/history')),2)
if __name__=='__main__':unittest.main(verbosity=2)
