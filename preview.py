"""Serve a selected simulator and its local resources on a temporary loopback port."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import quote, unquote, urlsplit
from secrets import token_urlsafe
import mimetypes
from manager import catalog, safe


def start(root, version):
    m = catalog(root)
    entries = m['entries'] + m.get('trash', [])
    entry = next(e for e in entries if e['id'] == version)
    page = 'labs/' + entry['path']
    actual = 'labs/trash/' + entry['path'] if entry in m.get('trash', []) else page
    safe(root, actual).stat()
    prefix = '/' + token_urlsafe(24) + '/'

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            url = unquote(urlsplit(self.path).path)
            if not url.startswith(prefix) or self.headers.get('Host') != '127.0.0.1:' + str(self.server.server_port):
                return self.send_error(404)
            path = url[len(prefix):]
            if path != page and not (path.startswith(('assets/', 'labs/', 'src/data/')) and
                                     path.endswith(('.png','.mjs','.json','.css','.js','.webp','.svg'))):
                return self.send_error(404)
            try:
                data = safe(root, actual if path == page else path).read_bytes()
            except (ValueError, OSError):
                return self.send_error(404)
            mime = 'text/javascript' if path.endswith(('.js','.mjs')) else mimetypes.guess_type(path)[0]
            self.send_response(200)
            self.send_header('Content-Type', mime or 'application/octet-stream')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()

    def stop():
        server.shutdown()
        server.server_close()

    return 'http://127.0.0.1:' + str(server.server_port) + prefix + quote(page), stop
