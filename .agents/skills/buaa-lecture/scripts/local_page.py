"""Serve exactly one in-memory HTML page to this machine only."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit

def serve_one(path, port):
    if path.suffix.lower()!='.html':
        raise ValueError('仅允许提供成品 HTML')
    body=path.read_bytes()
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host")!=host or urlsplit(self.path).path not in ("/","/index.html"):
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            if self.command!="HEAD":
                self.wfile.write(body)
        do_HEAD=do_GET
        def log_message(self,*args): pass
    with ThreadingHTTPServer(("127.0.0.1",port),Page) as server:
        host=f"127.0.0.1:{server.server_port}"
        print("http://"+host+"/",flush=True)
        server.serve_forever()
