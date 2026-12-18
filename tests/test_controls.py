"""Each control must trip the starter vectors for the rule it breaks, and only the
vectors listed here, so a vector that stops catching its fault, or starts flagging an
unrelated one, shows up as a test failure. Contributed vector files are checked against
the reference PEP in test_reference.py."""

import os

import pytest

from harness.controls import CONTROLS
from harness.runner import PASS, factory_for, run_all
from harness.vectors import DEFAULT_DIR, load

VECTORS = load([os.path.join(DEFAULT_DIR, "pdp-metadata-818.json")])
RULE_OF = {v["id"]: v["rule"] for v in VECTORS}

# control: (rule it breaks, {vector id: status})
EXPECTED = {
    # Also trips the vectors where it calls an endpoint from retained metadata.
    "DefaultPathAlwaysPEP": ("R1", {"V01": "FAIL", "V11": "FAIL", "V12": "FAIL", "V14": "FAIL"}),
    "HostRootDefaultPEP": ("R2", {"V04": "INFO"}),
    "NeverDefaultPEP": ("R2", {"V03": "INFO", "V04": "INFO"}),
    "FallbackOnAnyFailurePEP": ("R3", {"V05": "FAIL", "V06": "FAIL", "V07": "FAIL", "V12": "FAIL"}),
    "FallbackOnInvalidMetadataPEP": ("R4", {"V08": "FAIL", "V09": "FAIL", "V10": "FAIL"}),
    "NoIdentifierCheckPEP": ("R4", {"V10": "FAIL"}),
    # A new instance that shares the state is the same fault seen across instances.
    "ForgetsOn404PEP": ("R5", {"V11": "FAIL", "V14": "FAIL"}),
    "IgnoresExpectationPEP": ("R6", {"V13": "FAIL"}),
    "PerProcessStatePEP": ("R7", {"V14": "FAIL"}),
    "DefaultForMissingEndpointPEP": ("R8", {"V02": "FAIL"}),
}


def test_every_control_has_an_expectation():
    assert set(EXPECTED) == set(CONTROLS)


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_control_trips_exactly_its_vectors(name):
    rule, expected = EXPECTED[name]
    results = run_all(VECTORS, factory_for(CONTROLS[name]))
    actual = {r.vector_id: r.status for r in results if r.status != PASS}
    assert actual == expected, "\n".join(r.line() for r in results if r.status != PASS)
    assert any(RULE_OF[vid] == rule for vid in actual), f"{name} trips no {rule} vector"
