"""Launch Android REST API and BC20 TCP receiver in one process."""
import argparse, logging, threading
from http.server import ThreadingHTTPServer
import server
from bc20_gateway import TCPServer, TCPHandler

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--host',default='127.0.0.1',help='bind address for both services')
    p.add_argument('--http-port',type=int,default=8000)
    p.add_argument('--tcp-port',type=int,default=1001)
    a=p.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    server.init()
    with TCPServer((a.host,a.tcp_port),TCPHandler) as tcp, ThreadingHTTPServer((a.host,a.http_port),server.Handler) as http:
        threading.Thread(target=tcp.serve_forever,daemon=True).start()
        threading.Thread(target=server.offline_worker,daemon=True).start()
        print(f'HTTP {a.host}:{a.http_port} | BC20 TCP {a.host}:{a.tcp_port}',flush=True)
        try: http.serve_forever()
        except KeyboardInterrupt: pass
        finally: tcp.shutdown()
if __name__=='__main__': main()
