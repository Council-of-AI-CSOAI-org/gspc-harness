from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
from rooted_capsule import fixture
from variation import variation

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/health':
            value={'status':'research-only'}
        elif self.path in ('/', '/evidence'):
            value=fixture(Path(__file__).with_name('receipt.json'))
        elif self.path in [f'/variant/{i}' for i in range(8)]:
            value=variation(int(self.path[-1]))
        else:
            self.send_error(404); return
        data=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        self.send_error(405)
ThreadingHTTPServer(('0.0.0.0',7860), Handler).serve_forever()
