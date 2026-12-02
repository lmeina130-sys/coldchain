"""BC20 TCP stream receiver. Framing: ASCII &end=1; authenticated demo/private network only."""
import hmac
import logging
import re
import socketserver
import uuid
from urllib.parse import parse_qsl
import server

END = b'&end=1'
MAX_FRAME = 512
FIELDS = {'latitude', 'longitude', 'TEMP', 'HUMI', 'ID', 'number', 'key'}
NUMBER = re.compile(r'^[A-Za-z0-9_-]{1,48}$')

class Framer:
    def __init__(self): self.buffer = bytearray()
    def feed(self, data):
        self.buffer.extend(data)
        while True:
            pos = self.buffer.find(END)
            if pos < 0:
                if len(self.buffer) > MAX_FRAME: raise ValueError('frame too long or missing end marker')
                return
            if pos > MAX_FRAME: raise ValueError('frame too long')
            raw = bytes(self.buffer[:pos]); del self.buffer[:pos+len(END)]
            yield raw


def decode(raw, key):
    # Do not infer message boundaries from TCP recv() or the length of IMSI.
    pairs = parse_qsl(raw.decode('ascii'), keep_blank_values=True, strict_parsing=True, max_num_fields=8)
    d = dict(pairs)
    if len(pairs)!=len(d) or set(d)!=FIELDS: raise ValueError('invalid fields')
    if not hmac.compare_digest(d['key'].encode(),key.encode()): raise ValueError('invalid device key')
    if not NUMBER.fullmatch(d['number']): raise ValueError('invalid number')
    if not re.fullmatch(r'\d{1,10}',d['ID']): raise ValueError('invalid packet ID')
    if bool(d['latitude']) != bool(d['longitude']): raise ValueError('incomplete GPS')
    lat=float(d['latitude']) if d['latitude'] else None
    lon=float(d['longitude']) if d['longitude'] else None
    # Original ID restarts from zero on reboot; it is not a durable deduplication key.
    return {'device_id':d['number'],'message_id':uuid.uuid4().hex,'sample_time':server.NOW(),
            'temperature':float(d['TEMP']),'humidity':float(d['HUMI']), 'latitude':lat,'longitude':lon,'packet_id':int(d['ID'])}

class TCPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(90)
        framer=Framer()
        try:
            while True:
                data=self.request.recv(2048)
                if not data: return
                for raw in framer.feed(data):
                    try:
                        p=decode(raw,server.DEVICE_KEY)
                        server.ingest(p)
                        logging.info('accepted device=%s packet=%s',p['device_id'],p['packet_id'])
                    except (ValueError, UnicodeError, OverflowError):
                        logging.warning('rejected invalid terminal frame')
        except (OSError,ValueError):
            logging.info('TCP connection closed or framing error')

class TCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True
