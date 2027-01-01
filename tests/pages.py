import http.server
import threading


class PageHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        port = self.connection.getsockname()[1]
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(f"""
            <!doctype html><title>{self.path}</title><h1>{self.path}</h1>
            <a id="other-site" href="http://127.0.0.1:{port}/other">other site</a>
            <a id="same-site" href="/same">same site</a>
        """.encode())

    def log_message(self, format, *args):
        pass


def serve():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PageHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
