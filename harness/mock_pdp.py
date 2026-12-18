"""A mock Policy Decision Point.

It answers the metadata request the way a vector phase asks (a valid document, 404,
a timeout, a dropped connection, 503, or metadata that fails validation), answers every
API request with 200, and records every request it receives, so a test can see which
URL the PEP calls. The mock speaks plain HTTP on 127.0.0.1; see the README.
"""

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .spec import APIS, ENDPOINT_PARAMS, WELL_KNOWN

# Published endpoints deliberately differ from the default paths, so a request shows
# which of the two the PEP used.
PUBLISHED_PATHS = {
    "evaluation": "/pdp-api/evaluation",
    "evaluations": "/pdp-api/evaluations",
    "subject_search": "/pdp-api/search-subjects",
    "resource_search": "/pdp-api/search-resources",
    "action_search": "/pdp-api/search-actions",
}

# Where metadata with a mismatched policy_decision_point sends the PEP.
MIXUP_PATH = "/mixup/evaluation"

METADATA_BEHAVIOURS = (
    "valid",
    "404",
    "timeout",
    "connection_failure",
    "5xx",
    "invalid_json",
    "missing_required",
    "identifier_mismatch",
)


class MockPDP:
    def __init__(self, timeout_delay: float = 1.0):
        self.timeout_delay = timeout_delay
        self.requests = []  # (method, path) in arrival order
        self._lock = threading.Lock()
        self._behaviour = "valid"
        self._omit = frozenset()
        self._server = None

    # -- lifecycle -------------------------------------------------------------------

    def start(self) -> "MockPDP":
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler_class())
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.02},
                         daemon=True).start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    @property
    def base(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def identifier(self, path: str = "") -> str:
        return self.base + path

    # -- configuration and observation ----------------------------------------------

    def configure(self, behaviour: str, omit=()) -> None:
        if behaviour not in METADATA_BEHAVIOURS:
            raise ValueError(f"unknown metadata behaviour {behaviour!r}")
        unknown = set(omit) - set(APIS)
        if unknown:
            raise ValueError(f"unknown API names in omit: {sorted(unknown)}")
        with self._lock:
            self._behaviour = behaviour
            self._omit = frozenset(omit)

    def mark(self) -> int:
        with self._lock:
            return len(self.requests)

    def api_requests_since(self, mark: int):
        """Requests other than the metadata request, made since mark."""
        with self._lock:
            return [r for r in self.requests[mark:] if not r[1].startswith(WELL_KNOWN)]

    def metadata_document(self, identifier_path: str) -> dict:
        doc = {"policy_decision_point": self.identifier(identifier_path)}
        for api in APIS:
            if api not in self._omit:
                doc[ENDPOINT_PARAMS[api]] = self.base + PUBLISHED_PATHS[api]
        return doc

    # -- HTTP ------------------------------------------------------------------------

    def _handler_class(self):
        pdp = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _record(self):
                with pdp._lock:
                    pdp.requests.append((self.command, self.path))
                    return pdp._behaviour

            def _send(self, status, body=b"", content_type="application/json"):
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # the PEP gave up (a timeout vector)
                self.close_connection = True

            def do_GET(self):
                behaviour = self._record()
                if not self.path.startswith(WELL_KNOWN):
                    return self._send(404, b'{"error":"not found"}')
                identifier_path = self.path[len(WELL_KNOWN):]
                if behaviour == "404":
                    return self._send(404, b'{"error":"no metadata"}')
                if behaviour == "5xx":
                    return self._send(503, b'{"error":"unavailable"}')
                if behaviour == "connection_failure":
                    self.close_connection = True
                    try:
                        self.connection.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    return
                if behaviour == "invalid_json":
                    return self._send(200, b'{"policy_decision_point": ')
                doc = pdp.metadata_document(identifier_path)
                if behaviour == "missing_required":
                    doc.pop("access_evaluation_endpoint", None)
                elif behaviour == "identifier_mismatch":
                    doc["policy_decision_point"] = pdp.identifier("/another-pdp")
                    doc["access_evaluation_endpoint"] = pdp.base + MIXUP_PATH
                elif behaviour == "timeout":
                    time.sleep(pdp.timeout_delay)
                return self._send(200, json.dumps(doc).encode())

            def do_POST(self):
                self._record()
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                if "search" in self.path:
                    return self._send(200, b'{"results": []}')
                return self._send(200, b'{"decision": true}')

        return Handler
