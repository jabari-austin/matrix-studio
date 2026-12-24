"""Local Matrix Studio API. No command execution or arbitrary file access."""
import base64
import hmac
import json
import os
import secrets
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from orientation import pose
from program import STATE, FILE, atomic, check, live, read, temperature, uptime, validate
from views import render
from weather import load_weather

WEB = Path(__file__).with_name("web")
KEY = (Path(os.getenv("CREDENTIALS_DIRECTORY", STATE))/"access.key").read_text().strip()
LOCK = threading.Lock()
LIMIT = threading.BoundedSemaphore(6)
check(len(KEY) >= 16, "Missing access key")


def api(route, request):
    config = read()
    if route == "/state":
        return config
    if route == "/status":
        weather = load_weather()
        return dict(live=live(), temperature=temperature(), uptime=uptime(), pose=pose(),
                    weather=weather["current"]["time"] if weather else None,
                    stale=weather and weather["stale"])
    if route == "/preview":
        draft = validate(request["program"])
        row = next(r for r in draft["rows"] if r["id"] == request["id"])
        frame = render(row, datetime.now(), load_weather(), draft["angle"],
                       min(abs(float(request.get("elapsed", 0))), 3600),
                       [r["id"] for r in draft["rows"] if r["enabled"]])
        return dict(width=frame.width, pixels=base64.b64encode(frame.tobytes()).decode())
    if route == "/image":
        # The browser decodes and scales the image. Accept exactly 2048 RGB pixels.
        raw = base64.b64decode(request["pixels"], validate=True)
        width = request["width"]
        check(width in (32, 64) and len(raw)==6144, "Expected a 32 by 64 image")
        check(sum(1 for _ in STATE.glob("*.png")) < 512, "Artwork storage full")
        name = secrets.token_hex(16)
        Image.frombytes("RGB", (width, 2048//width), raw).save(STATE/(name+".png"))
        return dict(asset=name)
    if route == "/save":
        new = validate(request["program"])
        cal = new.get("calibration")
        if cal is not None:
            check(len(cal)==2 and all(type(n) is int and 1<=abs(n)<=3 for n in cal)
                  and abs(cal[0]) != abs(cal[1]), "Calibration needs two different axes")
        check(not new["auto"] or cal, "Calibrate the sensor first")
        check(config["revision"] == new["revision"], "Another device saved edits. Reload before saving.")
        new["revision"] += 1
        atomic(FILE, new)
        return new
    raise ValueError("Unknown route")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, mime="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        static = {"/":("index.html","text/html; charset=utf-8"),
                  "/manifest.webmanifest":("manifest.webmanifest","application/manifest+json"),
                  "/matrix-led.svg":("matrix-led.svg","image/svg+xml"),
                  "/matrix-180.png":("matrix-180.png","image/png"),
                  "/matrix-192.png":("matrix-192.png","image/png"),
                  "/matrix-512.png":("matrix-512.png","image/png"),
                  "/cube.svg":("cube.svg","image/svg+xml"),
                  "/favicon.ico":("favicon.ico","image/x-icon"),
                  "/favicon.svg":("favicon.svg","image/svg+xml"),
                  "/app.js":("app.js","text/javascript; charset=utf-8"),
                  "/style.css":("style.css","text/css; charset=utf-8")}
        if self.path not in static:
            return self.send(404,b"{}")
        name, mime = static[self.path]
        self.send(200,(WEB/name).read_bytes(),mime)

    def do_POST(self):
        if not hmac.compare_digest(self.headers.get("Authorization","").encode(), ("Bearer "+KEY).encode()):
            return self.send(401, b'{"error":"Check your access key"}')
        try:
            n = int(self.headers.get("Content-Length",0))
            check(0<n<=65536, "Request too large")
            request = json.loads(self.rfile.read(n))
            with LOCK:
                response = api(self.path, request)
            self.send(200, json.dumps(response).encode())
        except (KeyError, ValueError, OSError, TypeError, StopIteration, AttributeError, OverflowError) as exc:
            self.send(400,json.dumps({"error":str(exc)[:160] or "Invalid request"}).encode())


class Server(ThreadingHTTPServer):
    def process_request(self, request, address):
        if not LIMIT.acquire(False):
            return self.shutdown_request(request)
        request.settimeout(10)
        super().process_request(request,address)

    def process_request_thread(self, *args):
        try:
            super().process_request_thread(*args)
        finally:
            LIMIT.release()


if __name__ == "__main__":
    Server((os.getenv("MATRIX_BIND","0.0.0.0"),8080),Handler).serve_forever()
