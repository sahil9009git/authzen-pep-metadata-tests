"""A reference PEP for the metadata rules in Section 10.1 and the Metadata Caching
note, as amended by openid/authzen#818 at 5e6d46a.

The PEP keeps what it knows about a PDP in a store keyed by the PDP identifier:
whether it has retrieved valid metadata before, and the last valid document. Passing the
same store to several instances models a deployment that shares this state.
"""

import http.client
import json
import socket
import urllib.error
import urllib.request

from .spec import ENDPOINT_PARAMS, default_url, metadata_url


class PEPError(Exception):
    """The PEP made no API request."""


class Unavailable(PEPError):
    """Metadata could not be retrieved or validated, and no request URL may be formed."""


class Unsupported(PEPError):
    """Valid metadata omits the endpoint parameter, so the PDP does not offer this API."""


class RetrievalError(Exception):
    """A timeout or a connection failure."""


class HttpClient:
    def __init__(self, timeout: float):
        self.timeout = timeout
        # Ignore proxy settings from the environment: the mock PDP is on 127.0.0.1.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(self, url):
        req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except (urllib.error.URLError, socket.timeout, TimeoutError,
                ConnectionError, http.client.HTTPException) as e:
            raise RetrievalError(f"{type(e).__name__}: {e}") from e

    def post_json(self, url, body):
        data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                resp.read()
                return resp.status
        except urllib.error.HTTPError as e:
            return e.code


# Outcomes of a metadata retrieval.
VALID, ABSENT, FAILURE = "valid", "absent", "failure"
# Kinds of failure, so the controls can each mishandle one of them.
RETRIEVAL, INVALID, NOT_FOUND = "retrieval", "invalid", "404"


class ReferencePEP:
    """Follows the text. In short:

    - a valid document's endpoint parameter is the request URL; a missing one means the
      PDP does not offer that API;
    - only a 404 means no metadata, and then the default path is appended to the PDP
      identifier;
    - a timeout, connection failure, 5xx or invalid document is a failure, and so is a
      404 once valid metadata has been retrieved (by any instance sharing the store) or
      when the PEP is configured to expect metadata;
    - after a failure the PEP uses retained metadata if it has some (a local retention
      choice that the text allows), and otherwise makes no request.
    """

    def __init__(self, identifier, *, store=None, expect_metadata=False, timeout=0.3,
                 require_https=True):
        if require_https and not identifier.startswith("https://"):
            raise ValueError("the PDP identifier must use the https scheme")
        self.identifier = identifier
        self.store = store if store is not None else {}
        self.expect_metadata = expect_metadata
        self.http = HttpClient(timeout)
        self._current = None  # (VALID, doc) or (ABSENT, None) while fresh in this process

    # -- state -----------------------------------------------------------------------

    def _state(self):
        return self.store.setdefault(self.identifier, {"retrieved": False, "metadata": None})

    def force_metadata_refresh(self):
        """Treat any cached result as stale, so the next call retrieves metadata again."""
        self._current = None

    def _expects_metadata(self):
        return self.expect_metadata or self._state()["retrieved"]

    # -- retrieval and validation ----------------------------------------------------

    def _retrieve(self):
        """Returns (VALID, doc), (ABSENT, None) or (FAILURE, (kind, reason))."""
        try:
            status, body = self.http.get(metadata_url(self.identifier))
        except RetrievalError as e:
            return FAILURE, (RETRIEVAL, str(e))
        if status == 404:
            if self._expects_metadata():
                return FAILURE, (NOT_FOUND, "404 from a PDP whose metadata was retrieved before or is expected")
            return ABSENT, None
        if status != 200:
            return FAILURE, (RETRIEVAL, f"HTTP {status}")
        try:
            doc = json.loads(body)
        except ValueError:
            return FAILURE, (INVALID, "the metadata is not valid JSON")
        problem = self._validate(doc)
        if problem:
            return FAILURE, (INVALID, problem)
        return VALID, doc

    def _validate(self, doc):
        if not isinstance(doc, dict):
            return "the metadata is not a JSON object"
        if doc.get("policy_decision_point") != self.identifier:
            return "policy_decision_point is not identical to the PDP identifier"
        if not doc.get("access_evaluation_endpoint"):
            return "access_evaluation_endpoint (REQUIRED) is missing"
        return None

    def _on_failure(self, kind, reason):
        """Hook for controls: what to do with a failure before the retention step."""
        return FAILURE, (kind, reason)

    # -- request URLs ----------------------------------------------------------------

    def _endpoint(self, doc, api):
        url = doc.get(ENDPOINT_PARAMS[api])
        if not url:
            raise Unsupported(f"the metadata has no {ENDPOINT_PARAMS[api]}")
        return url

    def _default(self, api):
        return default_url(self.identifier, api)

    def _retain(self, doc):
        """Local retention policy: keep using retained metadata. The text leaves this
        to the PEP; it affects only availability."""
        return True

    def request_url(self, api):
        if self._current is None:
            outcome, value = self._retrieve()
            if outcome == FAILURE:
                outcome, value = self._on_failure(*value)
            if outcome == VALID:
                state = self._state()
                state["retrieved"] = True
                state["metadata"] = value
                self._current = (VALID, value)
            elif outcome == ABSENT:
                self._current = (ABSENT, None)
            else:
                kind, reason = value
                retained = self._state()["metadata"]
                if retained is not None and self._retain(retained):
                    return self._endpoint(retained, api)
                raise Unavailable(reason)
        outcome, doc = self._current
        if outcome == VALID:
            return self._endpoint(doc, api)
        return self._default(api)

    def call(self, api, body=None):
        url = self.request_url(api)
        self.http.post_json(url, body or {})
        return url
