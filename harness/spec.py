"""Values from the AuthZEN Authorization API 1.0 text, as amended by openid/authzen#818 at 5e6d46a."""

from urllib.parse import urlsplit

SPEC_REF = "openid/authzen#818 at 5e6d46a059cd1845dd22587f59052b011dce0708"

WELL_KNOWN = "/.well-known/authzen-configuration"

# Table "API Endpoint Overview" (Transport, HTTPS JSON Binding).
DEFAULT_PATHS = {
    "evaluation": "/access/v1/evaluation",
    "evaluations": "/access/v1/evaluations",
    "subject_search": "/access/v1/search/subject",
    "resource_search": "/access/v1/search/resource",
    "action_search": "/access/v1/search/action",
}

ENDPOINT_PARAMS = {
    "evaluation": "access_evaluation_endpoint",
    "evaluations": "access_evaluations_endpoint",
    "subject_search": "search_subject_endpoint",
    "resource_search": "search_resource_endpoint",
    "action_search": "search_action_endpoint",
}

APIS = tuple(DEFAULT_PATHS)


def metadata_url(identifier: str) -> str:
    """The metadata URL: the well-known string goes between the host and the path
    (Obtaining Policy Decision Point Metadata)."""
    parts = urlsplit(identifier)
    path = parts.path.rstrip("/")
    return f"{parts.scheme}://{parts.netloc}{WELL_KNOWN}{path}"


def default_url(identifier: str, api: str) -> str:
    """The default-path URL: the default path appended to the PDP identifier (Section 10.1 as amended)."""
    return identifier.rstrip("/") + DEFAULT_PATHS[api]


def is_default_path(path: str) -> bool:
    return any(path.endswith(p) for p in DEFAULT_PATHS.values())
