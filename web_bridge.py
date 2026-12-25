"""Loopback HTTP -> E-Link framed USB protocol. No Internet proxy or CORS."""
from __future__ import annotations
import base64
import binascii
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ASSETS = {"/": "text/html; charset=utf-8", "/style.css": "text/css; charset=utf-8",
          "/app.js": "application/javascript; charset=utf-8"}
GET_API = {"/api/config", "/api/status"}
POST_API = {"/api/config", "/api/test", "/api/reboot"}
MAX_BODY = 7168
MAX_ASSET = 256 * 1024

class Bridge:
    def __init__(self, session):
        self.session = session
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.bridge = self
        self.server.daemon_threads = True
        self.host = "127.0.0.1:" + str(self.server.server_port)
        self.url = "http://" + self.host
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": .1}, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def web(self, path, method, admin, body=None, offset=0):
        fields = {"path": path, "method": method, "offset": offset}
        if method == "POST":
            fields.update(body=body, write=1)
        reply = self.session.request("web", admin, timeout=5, **fields)
        status = reply.get("status")
        if type(status) is not int or not 200 <= status <= 599:
            raise ValueError("Ugyldig HTTP-svar fra E-Link.")
        return status, reply

    def asset(self, path, admin):
        result = bytearray()
        total = None
        while True:
            status, reply = self.web(path, "GET", admin, offset=len(result))
            if status != 200:
                return status, reply.get("body", {}), False
            size = reply.get("total")
            if (type(size) is not int or not 0 < size <= MAX_ASSET or
                (total is not None and total != size) or reply.get("offset") != len(result)):
                raise ValueError("Ugyldig filstørrelse eller offset fra E-Link.")
            total = size
            chunk = bytes.fromhex(reply["hex"])
            if not chunk or len(chunk) > 1024 or len(result)+len(chunk)>total:
                raise ValueError("Ugyldig datablokk fra E-Link.")
            result.extend(chunk)
            if len(result) == total:
                return 200, bytes(result), True

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *args):
        # Do not log admin credentials, config, or request payloads.
        pass

    def send_data(self, status, body, typ="application/json; charset=utf-8", gzip=False):
        if isinstance(body, dict):
            body = json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        if status == 401:
            self.send_header("WWW-Authenticate", 'Basic realm="E-Link", charset="UTF-8"')
        if gzip:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def err(self, status, text):
        self.send_data(status, {"error": text})

    def do_GET(self):
        self.handle_web("GET")

    def do_POST(self):
        self.handle_web("POST")

    def handle_web(self, method):
        bridge = self.server.bridge
        # Bind only loopback; disallow rebinding and cross-origin pages.
        if self.headers.get("Host") != bridge.host:
            return self.err(403, "Ugyldig vertsadresse.")
        origin = self.headers.get("Origin")
        if (origin and origin != bridge.url) or self.headers.get("Sec-Fetch-Site") == "cross-site":
            return self.err(403, "Forespørsel fra annet nettsted avvist.")
        parsed = urlsplit(self.path)
        path = parsed.path
        if parsed.netloc or parsed.scheme or parsed.query:
            return self.err(404, "Ikke funnet.")
        if method == "GET" and path not in ASSETS and path not in GET_API:
            return self.err(404, "Ikke funnet.")
        if method == "POST" and path not in POST_API:
            return self.err(404, "Ikke funnet.")
        auth = self.headers.get("Authorization", "")
        admin = ""
        if auth.startswith("Basic "):
            try:
                raw = base64.b64decode(auth[6:], validate=True)
                try: decoded = raw.decode("utf-8")
                except UnicodeDecodeError: decoded = raw.decode("latin-1")
                username, _, password = decoded.partition(":")
                if username == "admin" and len(password) <= 128:
                    admin = password
            except (ValueError, binascii.Error):
                return self.err(400, "Ugyldig innlogging.")
        body = None
        if method == "POST":
            if self.headers.get("X-ELink") != "1":
                return self.err(403, "Mangler E-Link forespørsel.")
            if self.headers.get_content_type() != "application/json":
                return self.err(415, "Forventet JSON.")
            try:
                size = int(self.headers.get("Content-Length", "-1"))
                if not 0 < size <= MAX_BODY:
                    return self.err(413, "Ugyldig størrelse på forespørsel.")
                data = self.rfile.read(size)
                if len(data) != size:
                    return self.err(400, "Ufullstendig forespørsel.")
                body = json.loads(data)
            except (ValueError, UnicodeError, OSError):
                return self.err(400, "Ugyldig JSON.")
        try:
            if path in ASSETS:
                status, payload, compressed = bridge.asset(path, admin)
                self.send_data(status, payload, ASSETS[path] if compressed else "application/json; charset=utf-8", compressed)
            else:
                status, response = bridge.web(path, method, admin, body)
                payload = response.get("body", {})
                if not isinstance(payload, dict):
                    raise ValueError("Ugyldig JSON-svar fra E-Link.")
                self.send_data(status, payload)
        except TimeoutError:
            self.err(504, "Ingen svar fra E-Link over USB. Vent ved omstart, og last siden på nytt.")
        except Exception:
            self.err(502, "USB-forbindelsen svarte ikke. Kontroller kabelen eller koble til på nytt.")
