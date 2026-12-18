import pytest

from harness.pep import ReferencePEP
from harness.runner import PASS, run_vector
from harness.vectors import load

VECTORS = load()


@pytest.mark.parametrize("vector", VECTORS, ids=[v["id"] for v in VECTORS])
def test_reference_pep_passes(vector):
    result = run_vector(vector)
    assert result.status == PASS, result.line()


def test_reference_pep_requires_https_by_default():
    with pytest.raises(ValueError):
        ReferencePEP("http://pdp.example.com")
