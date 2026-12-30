"""Zero-dependency HTTP API & web server for Check Battery Laptop (by Omar — Backend Engineer)."""

from __future__ import annotations

import json
import sys
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.service import AppService

WEB_DIR = ROOT / 'web'
SERVICE = AppService(ROOT / 'data' / 'check_battery_laptop.json')


class AppHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def _json(self, payload, status=HTTPStatus.OK):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        length = int(self.headers.get('Content-Length', '0'))
        return json.loads(self.rfile.read(length).decode('utf-8')) if length > 0 else {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ('/api/items', '/api/check-battery-laptop'):
            self._json({'items': SERVICE.list_all()})
            return
        if path == '/':
            self.path = '/index.html'
        super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            data = self._body()
            if path in ('/api/items', '/api/check-battery-laptop'):
                self._json(SERVICE.add(data.get('title', ''), data.get('notes', '')), HTTPStatus.CREATED)
            elif path == '/api/toggle':
                self._json(SERVICE.toggle(str(data['item_id'])))
            elif path == '/api/delete':
                SERVICE.delete(str(data['item_id']))
                self._json({'ok': True})
            else:
                self._json({'error': 'Not found'}, HTTPStatus.NOT_FOUND)
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            self._json({'error': str(exc)}, HTTPStatus.BAD_REQUEST)


if __name__ == '__main__':
    server = ThreadingHTTPServer(('127.0.0.1', 8080), AppHandler)
    print('Check Battery Laptop running at http://127.0.0.1:8080')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
