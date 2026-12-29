"""Loopback-only HTTP interface to the project engine."""
import argparse
import csv
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from engine import PORT, TITLE, run

ROOT = Path(__file__).resolve().parent


def demo():
    payload = {p.stem: p.read_text(encoding='utf-8') for p in (ROOT/'samples').glob('*.csv')}
    payload['csv'] = payload.pop('batch')
    payload['question'] = 'total revenue by region'
    return payload


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200):
        html = isinstance(data, str)
        body = (data if html else json.dumps(data, allow_nan=False)).encode()
        self.send_response(status)
        self.send_header('Content-Type', ('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        hosts = [f'{h}:{self.server.server_port}' for h in ('localhost','127.0.0.1')]
        return (self.headers.get('Host') in hosts and
                self.headers.get('Origin') in [None, *['http://'+h for h in hosts]])

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path == '/':
            return self.reply((ROOT/'dashboard.html').read_text(encoding='utf-8').replace('APP_TITLE', TITLE))
        if self.path == '/demo':
            return self.reply(demo())
        self.send_error(404)

    def do_POST(self):
        if not self.allowed() or self.path != '/run' or self.headers.get_content_type() != 'application/json':
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 6000000:
                raise ValueError('Combined request must fit in 6 MB.')
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict) or any(not isinstance(payload.get(k,''), str)
                                                   for k in ('csv','baseline','question')):
                raise ValueError('Use text inputs.')
            result = run(payload)
        except (csv.Error, ValueError, KeyError, TypeError) as exc:
            return self.reply({'error':str(exc)}, 400)
        except Exception:
            return self.reply({'error':'Processing failed. Check file permissions and inputs.'}, 500)
        self.reply(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=PORT)
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        print(f'{TITLE}  http://127.0.0.1:{server.server_port}  |  Ctrl+C to stop', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
