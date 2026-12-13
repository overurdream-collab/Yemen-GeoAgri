"""Secure-by-default loopback pilot, with no geometry persistence or access logs."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from urllib.error import URLError

from pipeline import DEMO, run

ASSETS=Path(__file__).parent/'web'
PATHS={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css'),
       '/broadbalk-2025-06-19.png':('broadbalk-2025-06-19.png','image/png')}
MAX_BODY=65536

class Handler(BaseHTTPRequestHandler):
    # Discard request logs (including URLs) so AOI metadata is never logged by this app.
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def _send(self,status,body,mime):
        self.send_response(status)
        self.send_header('Content-Type',mime if mime.startswith('image/') else mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self,status,data):
        self._send(status,json.dumps(data,ensure_ascii=False,allow_nan=False).encode(),'application/json')

    def _same_host(self):
        return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')

    def do_GET(self):
        if not self._same_host():
            return self._json(403,{'error':'عنوان غير مسموح.'})
        if self.path in PATHS:
            file,mime=PATHS[self.path]
            return self._send(200,(ASSETS/file).read_bytes(),mime)
        return self._json(404,{'error':'الصفحة غير موجودة.'})

    def do_POST(self):
        if not self._same_host() or self.headers.get('Origin')!=f"http://{self.headers.get('Host')}":
            return self._json(403,{'error':'طلب من مصدر غير مسموح.'})
        if self.path!='/api/analyze':
            return self._json(404,{'error':'الصفحة غير موجودة.'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 1<=length<=MAX_BODY or self.headers.get_content_type()!='application/json':
                return self._json(400,{'error':'أرسل طلب JSON صالح لا يتجاوز ٦٤ كيلوبايت.'})
            payload=json.loads(self.rfile.read(length))
            if not isinstance(payload,dict):
                raise ValueError()
            if payload.get('mode')=='public-example':
                geometry=DEMO
            elif payload.get('mode')=='field':
                if payload.get('consent') is not True:
                    return self._json(400,{'error':'يلزم إذن صاحب المزرعة وإقرار إرسال الصندوق المحيط.'})
                geometry=payload.get('geojson')
            else:
                raise ValueError()
            output=run(geometry,payload.get('start'),payload.get('end'))
            output['study_kind']=payload['mode']
        except (ValueError,TypeError,KeyError):
            return self._json(400,{'error':'تحقق من التواريخ وحدود الملف بصيغة GeoJSON في اليمن.'})
        except (URLError,RuntimeError,TimeoutError):
            return self._json(502,{'error':'تعذر الاتصال بمصدر الصور؛ ما عرضنا بيانات بديلة.'})
        return self._json(200,output)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', type=int, default=8080)
    args=p.parse_args()
    with HTTPServer(('127.0.0.1',args.port),Handler) as server:
        print(f'Yemen GeoAgri: http://127.0.0.1:{server.server_port}',flush=True)
        server.serve_forever()
