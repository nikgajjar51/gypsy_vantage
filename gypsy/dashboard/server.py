"""Local dashboard server (standard library only). Run via run_dashboard.py."""
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from dotenv import load_dotenv

from gypsy.dashboard.poller import Poller
from gypsy.ecoflow.client import EcoFlowClient

ROOT = Path(__file__).resolve().parents[2]
INDEX = Path(__file__).resolve().parent / "static" / "index.html"
APP = FastAPI()
STATIC_DIR = Path(__file__).parent / "static"

# Serve static assets (CSS, JS, images) if you add any later
APP.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@APP.get("/api/status")
async def read_status():
    # Replace with your EcoFlow logic
    return {"status": "online"}

@APP.get("/")
async def serve_dashboard():
    return FileResponse(STATIC_DIR / "index.html")

def make_server(poller, host, port):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/status":
                self._send(200, json.dumps(poller.snapshot()).encode(), "application/json")
            elif path in ("/", "/index.html"):
                self._send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path.split("?")[0] == "/api/refresh":
                refreshed = poller.request_refresh()
                snap = poller.snapshot()
                snap["refreshed"] = refreshed
                self._send(200, json.dumps(snap).encode(), "application/json")
            else:
                self._send(404, b"not found", "text/plain")

        def log_message(self, *args):  # keep the terminal quiet
            pass

    return ThreadingHTTPServer((host, port), Handler)


def main():
    load_dotenv(ROOT / ".env")
    settings = json.loads((ROOT / "config" / "settings.json").read_text())
    fleet = json.loads((ROOT / "config" / "fleet.json").read_text())["units"]

    client = EcoFlowClient(
        os.environ.get("ECOFLOW_ACCESS_KEY"),
        os.environ.get("ECOFLOW_SECRET_KEY"),
        os.environ.get("ECOFLOW_API_HOST", "https://api.ecoflow.com"),
    )
    poller = Poller(client, fleet, settings["poll_seconds"], settings.get("soc_source", "pack"),
                    settings.get("manual_refresh_min_gap_s", 3))
    poller.start()

    host, port = settings["host"], settings["port"]
    server = make_server(poller, host, port)
    url = f"http://{'127.0.0.1' if host in ('0.0.0.0', '') else host}:{port}"
    print(f"Gypsy dashboard running at {url}  (Ctrl+C to stop)")
    if host == "0.0.0.0":
        print("WARNING: listening on all network interfaces; there is no login on this page.")
    if settings.get("open_browser"):
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        poller.stop()
        server.server_close()
