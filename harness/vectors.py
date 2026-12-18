"""Loading and checking vector files. The format is described in the README."""

import glob
import json
import os

from .mock_pdp import METADATA_BEHAVIOURS
from .spec import APIS

EXPECTATIONS = ("published", "default", "no_default", "no_request")
SEVERITIES = ("fail", "info")

VECTOR_KEYS = {"id", "rule", "severity", "title", "identifier_path", "expect_metadata",
               "shared_state", "phases", "notes"}
PHASE_KEYS = {"instance", "metadata", "omit", "refresh", "call", "expect", "notes"}

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(HERE, "vectors")


class VectorError(ValueError):
    pass


def validate(vector: dict) -> None:
    vid = vector.get("id", "<no id>")

    def bad(msg):
        raise VectorError(f"{vid}: {msg}")

    extra = set(vector) - VECTOR_KEYS
    if extra:
        bad(f"unknown keys {sorted(extra)}")
    for key in ("id", "rule", "severity", "title", "phases"):
        if key not in vector:
            bad(f"missing {key!r}")
    if vector["severity"] not in SEVERITIES:
        bad(f"severity must be one of {SEVERITIES}")
    path = vector.get("identifier_path", "")
    if path and (not path.startswith("/") or "?" in path or "#" in path):
        bad("identifier_path must start with '/' and have no query or fragment")
    if not isinstance(vector["phases"], list) or not vector["phases"]:
        bad("phases must be a non-empty list")
    checked = 0
    for i, phase in enumerate(vector["phases"], 1):
        extra = set(phase) - PHASE_KEYS
        if extra:
            bad(f"phase {i}: unknown keys {sorted(extra)}")
        if phase.get("metadata") not in METADATA_BEHAVIOURS:
            bad(f"phase {i}: metadata must be one of {METADATA_BEHAVIOURS}")
        if phase.get("call") not in APIS:
            bad(f"phase {i}: call must be one of {APIS}")
        if set(phase.get("omit", [])) - set(APIS):
            bad(f"phase {i}: omit lists unknown APIs")
        if "expect" in phase:
            if phase["expect"] not in EXPECTATIONS:
                bad(f"phase {i}: expect must be one of {EXPECTATIONS}")
            checked += 1
    if not checked:
        bad("no phase has an 'expect'")


def load(paths=None):
    """Load vectors from the given files (default: every *.json in vectors/)."""
    if not paths:
        paths = sorted(glob.glob(os.path.join(DEFAULT_DIR, "*.json")))
    vectors, seen = [], set()
    for path in paths:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for vector in data["vectors"]:
            validate(vector)
            if vector["id"] in seen:
                raise VectorError(f"duplicate vector id {vector['id']} in {path}")
            seen.add(vector["id"])
            vectors.append(vector)
    return vectors
