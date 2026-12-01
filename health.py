import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

XRAY = ("127.0.0.1", 10000)


def pump(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        if self.path == "/goo" or self.path.startswith("/goo?"):
            self._proxy()
        else:
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def _proxy(self):
        try:
            upstream = socket.create_connection(XRAY, timeout=10)
        except OSError:
            self.send_response(502)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        upstream.settimeout(None)
        raw = f"{self.command} {self.path} {self.request_version}\r\n".encode()
        for k, v in self.headers.items():
            raw += f"{k}: {v}\r\n".encode()
        raw += b"\r\n"
        length = self.headers.get("Content-Length")
        if length:
            raw += self.rfile.read(int(length))
        upstream.sendall(raw)
        self.close_connection = True
        t = threading.Thread(
            target=pump, args=(upstream, self.connection), daemon=True
        )
        t.start()
        pump(self.connection, upstream)

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), H).serve_forever()
