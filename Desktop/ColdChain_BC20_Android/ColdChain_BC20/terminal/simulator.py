"""Generate the exact adapted BC20 wire format over TCP, no HTTP shortcut."""
import argparse, os, random, socket, time

def frame(device,seq,temp,hum,lat,lon,key):
    return f'latitude={lat}&longitude={lon}&TEMP={temp}&HUMI={hum}&ID={seq}&number={device}&key={key}&end=1'.encode('ascii')

def main():
    p=argparse.ArgumentParser();p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=1001);p.add_argument('--device',default='CC_001');p.add_argument('--mode',choices=['normal','alarm','no-gps','cycle'],default='normal');p.add_argument('--interval',type=float,default=3);p.add_argument('--key',default=os.getenv('COLDCHAIN_DEVICE_KEY','demo-device-key'));a=p.parse_args();seq=0
    if a.interval<=0: p.error('interval must be positive')
    while True:
        try:
            with socket.create_connection((a.host,a.port),timeout=5) as s:
                while True:
                    abnormal=a.mode=='alarm' or (a.mode=='cycle' and seq%12>=6)
                    t=random.randint(12,15) if abnormal else random.randint(3,6);h=random.randint(55,70)
                    lat,lon=('', '') if a.mode=='no-gps' else ('34.341568','108.939770')
                    data=frame(a.device,seq,t,h,lat,lon,a.key);s.sendall(data)
                    print(f'{a.device} packet={seq} temperature={t} humidity={h} GPS={bool(lat)}',flush=True)
                    seq=(seq+1)%2**32;time.sleep(a.interval)
        except OSError as e:
            print(f'connection unavailable: {e}; reconnect in 3s',flush=True);time.sleep(3)
if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: pass
