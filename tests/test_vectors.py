import json

import pytest

from harness.vectors import VectorError, load, validate


def test_shipped_vectors_load():
    vectors = load()
    assert len(vectors) >= 14
    assert len({v["id"] for v in vectors}) == len(vectors)


def test_every_rule_has_a_vector():
    rules = {v["rule"] for v in load()}
    assert {f"R{n}" for n in range(1, 9)} <= rules


def _vector(**overrides):
    v = {"id": "X1", "rule": "R1", "severity": "fail", "title": "t",
         "phases": [{"metadata": "valid", "call": "evaluation", "expect": "published"}]}
    v.update(overrides)
    return v


@pytest.mark.parametrize("bad", [
    _vector(severity="warn"),
    _vector(colour="red"),
    _vector(identifier_path="tenant1"),
    _vector(phases=[]),
    _vector(phases=[{"metadata": "valid", "call": "evaluation"}]),
    _vector(phases=[{"metadata": "teapot", "call": "evaluation", "expect": "published"}]),
    _vector(phases=[{"metadata": "valid", "call": "delete", "expect": "published"}]),
    _vector(phases=[{"metadata": "valid", "call": "evaluation", "expect": "maybe"}]),
])
def test_invalid_vectors_are_rejected(bad):
    with pytest.raises(VectorError):
        validate(bad)


def test_duplicate_ids_across_files_are_rejected(tmp_path):
    doc = {"vectors": [_vector()]}
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(doc))
    b.write_text(json.dumps(doc))
    with pytest.raises(VectorError):
        load([str(a), str(b)])
