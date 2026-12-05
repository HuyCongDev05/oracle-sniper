import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core.logger import logger


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args) -> None:
        pass  # UptimeRobot đã log, khỏi rác stdout


def start_health_server() -> None:
    # Cổng HTTP để Render coi là web service và UptimeRobot ping được
    port = int(os.getenv("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    logger.info("Health server nghe cổng %d", port)
