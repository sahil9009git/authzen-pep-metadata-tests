"""Runs vectors against a PEP and reports, for each, PASS, FAIL or INFO.

A PEP factory is called as factory(identifier, store=..., expect_metadata=..., timeout=...)
and must return an object with call(api) and force_metadata_refresh(). call() either
makes the API request or raises PEPError when it makes none.
"""

from dataclasses import dataclass, field

from .mock_pdp import PUBLISHED_PATHS, MockPDP
from .pep import PEPError, ReferencePEP
from .spec import DEFAULT_PATHS, is_default_path

PASS, FAIL, INFO = "PASS", "FAIL", "INFO"
_RANK = {PASS: 0, INFO: 1, FAIL: 2}


@dataclass
class VectorResult:
    vector_id: str
    rule: str
    title: str
    status: str = PASS
    details: list = field(default_factory=list)

    def line(self) -> str:
        text = f"{self.status:<4}  {self.vector_id} [{self.rule}] {self.title}"
        for d in self.details:
            text += f"\n        {d}"
        return text


def reference_factory(identifier, *, store, expect_metadata, timeout):
    # The mock PDP speaks plain HTTP on 127.0.0.1, so the https check is relaxed here.
    return ReferencePEP(identifier, store=store, expect_metadata=expect_metadata,
                        timeout=timeout, require_https=False)


def factory_for(cls):
    def make(identifier, *, store, expect_metadata, timeout):
        return cls(identifier, store=store, expect_metadata=expect_metadata,
                   timeout=timeout, require_https=False)
    make.__name__ = cls.__name__
    return make


def _describe(requests):
    return ", ".join(f"{m} {p}" for m, p in requests) or "no request"


def _check(phase, requests, identifier_path):
    """Returns None if the phase met its expectation, else the reason it did not."""
    expect, api = phase["expect"], phase["call"]
    posts = [r for r in requests if r[0] == "POST"]
    if expect == "published":
        want = PUBLISHED_PATHS[api]
        if posts == [("POST", want)]:
            return None
        return f"expected one request to the published endpoint {want}; the PEP sent {_describe(posts)}"
    if expect == "default":
        want = identifier_path.rstrip("/") + DEFAULT_PATHS[api]
        if posts == [("POST", want)]:
            return None
        return f"expected the default-path request {want} (SHOULD); the PEP sent {_describe(posts)}"
    if expect == "no_default":
        bad = [r for r in posts if is_default_path(r[1])]
        if not bad:
            return None
        return f"the PEP formed a default-path URL: {_describe(bad)}"
    if expect == "no_request":
        if not posts:
            return None
        return f"expected no API request; the PEP sent {_describe(posts)}"
    raise ValueError(expect)


def run_vector(vector, factory=reference_factory, timeout=0.3) -> VectorResult:
    result = VectorResult(vector["id"], vector["rule"], vector["title"])
    severity = FAIL if vector["severity"] == "fail" else INFO
    identifier_path = vector.get("identifier_path", "")
    pdp = MockPDP(timeout_delay=max(1.0, timeout * 3)).start()
    try:
        identifier = pdp.identifier(identifier_path)
        shared = {} if vector.get("shared_state") else None
        instances = {}

        def instance(name):
            if name not in instances:
                store = shared if shared is not None else {}
                instances[name] = factory(identifier, store=store,
                                          expect_metadata=vector.get("expect_metadata", False),
                                          timeout=timeout)
            return instances[name]

        for i, phase in enumerate(vector["phases"], 1):
            pdp.configure(phase["metadata"], phase.get("omit", ()))
            pep = instance(phase.get("instance", "A"))
            if phase.get("refresh"):
                pep.force_metadata_refresh()
            mark = pdp.mark()
            try:
                pep.call(phase["call"])
            except PEPError:
                pass  # no request: judged by what the mock saw
            except Exception as e:  # noqa: BLE001 - a crash is a finding, not a harness error
                result.status = FAIL
                result.details.append(f"phase {i}: the PEP raised {type(e).__name__}: {e}")
                continue
            if "expect" not in phase:
                continue
            reason = _check(phase, pdp.api_requests_since(mark), identifier_path)
            if reason:
                if _RANK[severity] > _RANK[result.status]:
                    result.status = severity
                result.details.append(f"phase {i}: {reason}")
    finally:
        pdp.stop()
    return result


def run_all(vectors, factory=reference_factory, timeout=0.3):
    return [run_vector(v, factory, timeout) for v in vectors]
