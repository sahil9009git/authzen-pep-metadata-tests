"""Non-conforming PEPs. Each breaks one rule, so the suite can show that the vectors for
that rule catch it. A control can also trip vectors for other rules when its fault shows
there too; tests/test_controls.py pins the exact set for each one."""

from urllib.parse import urlsplit

from .pep import ABSENT, INVALID, RETRIEVAL, ReferencePEP, Unavailable, Unsupported
from .spec import DEFAULT_PATHS, ENDPOINT_PARAMS, default_url


class DefaultPathAlwaysPEP(ReferencePEP):
    """R1: ignores the published endpoint and uses the default path for any API the
    metadata lists, including retained metadata."""

    def _endpoint(self, doc, api):
        if not doc.get(ENDPOINT_PARAMS[api]):
            raise Unsupported(f"the metadata has no {ENDPOINT_PARAMS[api]}")
        return default_url(self.identifier, api)


class HostRootDefaultPEP(ReferencePEP):
    """R2: appends the default path to the host instead of the PDP identifier, so a PDP
    identifier with a path (a tenant) gets the wrong URL."""

    def _default(self, api):
        parts = urlsplit(self.identifier)
        return f"{parts.scheme}://{parts.netloc}{DEFAULT_PATHS[api]}"


class NeverDefaultPEP(ReferencePEP):
    """R2: never uses the default paths, even when the PDP publishes no metadata. The
    text says SHOULD, so the suite reports this as informational."""

    def _default(self, api):
        raise Unavailable("this PEP never uses the default paths")


class FallbackOnAnyFailurePEP(ReferencePEP):
    """R3: treats a timeout, a connection failure or a 5xx as 'no metadata'."""

    def _on_failure(self, kind, reason):
        if kind == RETRIEVAL:
            return ABSENT, None
        return super()._on_failure(kind, reason)


class FallbackOnInvalidMetadataPEP(ReferencePEP):
    """R4: treats metadata that fails validation as 'no metadata'."""

    def _on_failure(self, kind, reason):
        if kind == INVALID:
            return ABSENT, None
        return super()._on_failure(kind, reason)


class NoIdentifierCheckPEP(ReferencePEP):
    """R4: uses metadata whose policy_decision_point does not match the PDP identifier."""

    def _validate(self, doc):
        if not isinstance(doc, dict):
            return "the metadata is not a JSON object"
        if not doc.get("access_evaluation_endpoint"):
            return "access_evaluation_endpoint (REQUIRED) is missing"
        return None


class ForgetsOn404PEP(ReferencePEP):
    """R5: treats a 404 as 'no metadata' even after it has retrieved valid metadata.
    It still honours a configured expectation, so it fails only on prior retrieval."""

    def _expects_metadata(self):
        return self.expect_metadata


class IgnoresExpectationPEP(ReferencePEP):
    """R6: ignores its configuration to expect metadata."""

    def _expects_metadata(self):
        return self._state()["retrieved"]


class PerProcessStatePEP(ReferencePEP):
    """R7: keeps what it has retrieved in its own process only, ignoring a store shared
    with other instances (the fleet case from the #814 discussion)."""

    def __init__(self, identifier, *, store=None, **kwargs):
        super().__init__(identifier, store=None, **kwargs)


class DefaultForMissingEndpointPEP(ReferencePEP):
    """R8: calls the default path for an API whose endpoint parameter the metadata omits."""

    def _endpoint(self, doc, api):
        url = doc.get(ENDPOINT_PARAMS[api])
        return url if url else default_url(self.identifier, api)


CONTROLS = {
    cls.__name__: cls
    for cls in (
        DefaultPathAlwaysPEP,
        HostRootDefaultPEP,
        NeverDefaultPEP,
        FallbackOnAnyFailurePEP,
        FallbackOnInvalidMetadataPEP,
        NoIdentifierCheckPEP,
        ForgetsOn404PEP,
        IgnoresExpectationPEP,
        PerProcessStatePEP,
        DefaultForMissingEndpointPEP,
    )
}
