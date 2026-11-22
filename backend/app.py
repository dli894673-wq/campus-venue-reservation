"""无第三方依赖的原型预览与健康检查服务。"""
import argparse
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
VERSION = "1.0.0"


class PrototypeHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND), **kwargs)

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            self.send_json({"status": "ok", "service": "campus-venue-prototype", "version": VERSION})
            return
        if path == "/api/rules":
            self.send_json({
                "granularityMinutes": 30,
                "maxDurationMinutes": 120,
                "adjacentGapMinutes": 0,
                "bookingWindowHours": 168,
                "autoReleaseAfterMinutes": 15,
                "suspension": {"rollingDays": 30, "validNoShows": 3, "days": 7},
            })
            return
        super().do_GET()


def main():
    parser = argparse.ArgumentParser(description="「智约」校园共享空间预约平台：原型预览服务")
    parser.add_argument("--bind", default="127.0.0.1", help="监听地址，默认仅本机")
    parser.add_argument("--port", type=int, default=8000, help="监听端口，默认 8000")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.bind, args.port), PrototypeHandler)
    print(f"Prototype: http://{args.bind}:{args.port}", flush=True)
    print(f"Health:    http://{args.bind}:{args.port}/api/health", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
