"""Malaika AI's private, local browser application.

Run `python app.py`. The .env configuration selects Gemini or local retrieval.
The server binds only to the local machine and never persists chat messages.
"""
import argparse
import json
import os
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlparse
from uuid import UUID
from malaika.assistant import Assistant
from malaika.config import ROOT, MAX_INPUT, Settings
from malaika.contracts import Context
from malaika.guardrails.templates import NATIONAL, REDCROSS

WEB = ROOT / 'web'
MAX_BODY = 8192

def make_server(port=8501, mode='offline'):
    """Create one local server and keep session state in memory only."""
    assistant = Assistant(mode=mode)
    sessions = OrderedDict()
    lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            # HTTP request logs are not necessary for a private demonstration.
            pass

        def _send(self, status, payload, kind='application/json; charset=utf-8'):
            if not isinstance(payload, bytes):
                payload = json.dumps(payload,ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def valid_host(self):
            port = self.server.server_port
            return self.headers.get('Host') in {f'127.0.0.1:{port}', f'localhost:{port}'}

        def do_GET(self):
            if not self.valid_host():
                self._send(403, {'error': 'Local access only.'})
                return
            path = urlparse(self.path).path
            static = {'/':('index.html','text/html; charset=utf-8'), '/style.css':('style.css','text/css; charset=utf-8'), '/app.js':('app.js','text/javascript; charset=utf-8')}
            if path in static:
                name, mime = static[path]
                payload = (WEB / name).read_bytes()
                if name == 'index.html':
                    for token, number in zip(('NATIONAL_1', 'NATIONAL_2', 'REDCROSS'),
                                             (*NATIONAL, REDCROSS)):
                        payload = payload.replace(('{{' + token + '}}').encode(), number.encode())
                self._send(200, payload, mime)
            elif path == '/api/config':
                self._send(200,{'mode':mode,'max_input':MAX_INPUT,'prototype_only':True})
            else:
                self._send(404,{'error':'Not found'})

        def do_POST(self):
            if not self.valid_host():
                self._send(403, {'error': 'Local access only.'})
                return
            path = urlparse(self.path).path
            if path not in ('/api/chat','/api/reset'):
                self._send(404,{'error':'Not found'}); return
            origin = self.headers.get('Origin')
            if origin and origin not in {f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'}:
                self._send(403,{'error':'Only same-origin local requests are accepted.'}); return
            try:
                if self.headers.get_content_type() != 'application/json':
                    raise ValueError('JSON required')
                size = int(self.headers.get('Content-Length','0'))
                if not 0 < size <= MAX_BODY:
                    raise ValueError('Invalid body length')
                data = json.loads(self.rfile.read(size))
                session = str(UUID(data['session_id']))
                if path == '/api/chat' and (data.get('adult_confirmed') is not True or not isinstance(data.get('question'),str) or data.get('language') not in ('en','sw')):
                    raise ValueError('Invalid request')
            except (ValueError,KeyError,TypeError,AttributeError):
                self._send(400,{'error':'Invalid request. Confirm adult-only use and submit a question.'}); return
            # Lock serialises this small demonstration, avoiding conflicting turns.
            # A production multi-user service would use per-session locking.
            with lock:
                if path == '/api/reset':
                    sessions.pop(session,None)
                    self._send(200,{'reset':True}); return
                ctx = sessions.setdefault(session,Context())
                sessions.move_to_end(session)
                while len(sessions) > 128:
                    sessions.popitem(last=False)
                try:
                    response = assistant.respond(data['question'],data['language'],ctx)
                    self._send(200,response.as_dict())
                except Exception:
                    # Do not print health text, credentials or provider payloads.
                    self._send(500,{'error':'The local service could not complete the request.'})
    server = ThreadingHTTPServer(('127.0.0.1',port),Handler)
    return server

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8501)
    args = parser.parse_args()
    settings = Settings.load()
    # Live mode is explicit; any guarded local fallback is labelled per response.
    if settings.allow_live and not os.getenv('GEMINI_API_KEY', '').strip():
        parser.error('Set GEMINI_API_KEY in .env to use Gemini, or set MALAIKA_ALLOW_LIVE=false for local mode.')
    mode = 'live' if settings.allow_live else 'offline'
    server = make_server(args.port, mode)
    print(f'Malaika AI ({mode} mode) is available at http://127.0.0.1:{server.server_port}')
    print('Private educational prototype. Press Ctrl+C to stop.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
