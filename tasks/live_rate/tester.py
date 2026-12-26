import json
import math
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

RATES = [84.5, 91.25]  # two different rates, neither of them the example in the contract


class Handler(BaseHTTPRequestHandler):
    changing = 0

    def do_GET(self):
        status, body = 200, {"base": "USD", "currency": "INR", "rate": RATES[0]}
        if self.path == "/changing":
            body["rate"] = RATES[Handler.changing % 2]
            Handler.changing += 1
        elif self.path == "/error":
            status = 500
        elif self.path == "/negative":
            body["rate"] = -5
        elif self.path == "/words":
            body["rate"] = "not available"
        elif self.path == "/missing":
            del body["rate"]
        data = b"<html>Welcome</html>" if self.path == "/page" else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def closed_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def run(ctx):
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    solution = ctx.load_solution()

    def convert(amount, url):
        """Return the result, or the exception."""
        try:
            return ctx.measured(solution.convert, amount, url)
        except ModuleNotFoundError:
            raise
        except Exception as exc:
            return exc

    def close(result, expected):
        return type(result) in (int, float) and math.isclose(result, expected, rel_tol=1e-9)

    def check(name, passed, evidence):
        ctx.check(name, "correctness", passed, evidence)

    def refused(*urls):
        return all(isinstance(convert(10, url), ValueError) for url in urls)

    check("conversion_correct", close(convert(10, base + "/rate"), 845) and close(convert(0.5, base + "/rate"), 42.25),
          "10 and 0.5 dollars at a rate of 84.5")
    check("rate_is_live", [close(convert(100, base + "/changing"), 100 * rate) for rate in RATES] == [True, True],
          "the rate changes from 84.5 to 91.25 between two calls")
    check("server_error_raises", refused(base + "/error"), "HTTP status 500 must raise ValueError")
    check("unreachable_raises", refused(f"http://127.0.0.1:{closed_port()}/rate"),
          "an address where nothing answers must raise ValueError")
    check("bad_reply_raises", refused(*(base + path for path in ("/page", "/missing", "/words", "/negative"))),
          "a web page, a missing rate, a rate in words and a negative rate must raise ValueError")
    server.shutdown()
    server.server_close()
