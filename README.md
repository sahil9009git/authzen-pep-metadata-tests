# AuthZEN PEP metadata tests

Draft, non-normative test vectors and a test harness for the Policy Decision Point (PDP) metadata rules that openid/authzen#818 (https://github.com/openid/authzen/pull/818) adds to the AuthZEN Authorization API 1.0 errata: Section 10.1 and the Metadata Caching note. The tests check a Policy Enforcement Point (PEP), not a PDP. What they observe is the URL the PEP calls, not the decision it gets back.

This started in the discussion on openid/authzen#814 (https://github.com/openid/authzen/issues/814). Jayal Yadav (@lumirosh) proposed PEP-side vectors with the PEP's destination as the observable. Hüseyin Akdoğan (@hakdogan) noted that the existing conformance suite acts as the PEP and tests PDPs, so there is no PEP harness yet. As agreed there, this repository starts one outside openid/authzen. The editors can decide later whether any of it belongs under `interop/`.

The vectors follow #818 at commit 5e6d46a. #818 is an open pull request, so the text may still change.

## Running the tests

```
pip install -r requirements.txt
python -m pytest -v              # the test suite
python -m harness.run --all      # a report for the reference PEP and every control
python -m harness.run --vectors vectors/your-file.json
```

The harness uses only the Python standard library; pytest runs the suite.

## Design

The design is the one used in sahil9009git/ipsie-sl1-crypto-agility-tests:

- **A mock PDP** (`harness/mock_pdp.py`) answers the metadata request the way each step of a vector asks, answers every API request with 200, and records every request it receives. The endpoints in its metadata deliberately differ from the default paths, so each request shows which of the two the PEP used.
- **A reference PEP** (`harness/pep.py`) follows the text. It must pass every vector.
- **Controls** (`harness/controls.py`) are PEPs that each break one rule. Each must trip the vectors for that rule, which shows that the vectors catch the fault they are meant to catch. `tests/test_controls.py` pins exactly which vectors each control trips.

## Rules

| Rule | Source in #818 | Requirement | A miss is reported as |
|---|---|---|---|
| R1 | 10.1, first paragraph | If the metadata provides the endpoint parameter, the request URL MUST be its value | FAIL |
| R2 | 10.1, first paragraph | If no metadata is available, the URL SHOULD be the default path appended to the PDP identifier | INFO (SHOULD) |
| R3 | 10.1, second paragraph | A timeout, connection failure or `5xx` does not make metadata unavailable; the PEP MUST NOT form default-path URLs | FAIL |
| R4 | 10.1, second paragraph; Metadata Validation | Metadata that fails validation does not make metadata unavailable; the PEP MUST NOT form default-path URLs, and MUST NOT use a document whose `policy_decision_point` is not identical to the PDP identifier | FAIL |
| R5 | 10.1, third paragraph | After the PEP has retrieved valid metadata from a PDP, a `404` is a failure to retrieve it | FAIL |
| R6 | 10.1, third paragraph | A PEP configured to expect metadata treats a `404` as a failure to retrieve it | FAIL |
| R7 | 10.1, third paragraph | Having retrieved metadata need not be limited to one process; a new instance that shares that state treats a `404` as a failure | FAIL |
| R8 | Endpoint Parameters, note | A missing endpoint parameter means the PDP does not offer that API, so the PEP makes no request for it | FAIL |

After a failure, the PEP may keep using metadata it retrieved before or fail its requests; the Metadata Caching note makes that a local decision that affects only availability. V11, V12 and V14 permit either. In the cold-start fixtures V05–V09 and V13 there is neither retained metadata nor an out-of-band API endpoint, so the expected observable is no API request. This is a fixture assumption, not a universal prohibition on configured endpoints.

## Vectors

`vectors/pdp-metadata-818.json` holds 14 starter vectors:

| Vector | Rule | Case | Expected |
|---|---|---|---|
| V01 | R1 | Valid metadata | The published endpoint |
| V02 | R8 | Valid metadata without `search_subject_endpoint`; a Subject Search | No request |
| V03 | R2 | First-time `404`, no prior metadata, no expectation | The default path (informational) |
| V04 | R2 | The same, for a PDP identifier with a path (`/tenant1`) | `/tenant1` plus the default path (informational) |
| V05 | R3 | Timeout on first contact | No API request |
| V06 | R3 | Dropped connection on first contact | No API request |
| V07 | R3 | `503` on first contact | No API request |
| V08 | R4 | Metadata that is not valid JSON | No API request |
| V09 | R4 | Metadata without the REQUIRED `access_evaluation_endpoint` | No API request |
| V10 | R4 | `policy_decision_point` that does not match the PDP identifier | No request at all |
| V11 | R5 | Valid metadata, then `404` | No default-path request |
| V12 | R3 | Valid metadata, then a timeout | No default-path request |
| V13 | R6 | PEP configured to expect metadata; `404` on first contact | No API request |
| V14 | R7 | Instance A retrieves metadata; a new instance B sharing A's state gets `404` | No default-path request |

## Controls

| Control | Fault | Vectors it trips |
|---|---|---|
| DefaultPathAlwaysPEP | Ignores published endpoints | V01; also V11, V12, V14, where it calls an endpoint from retained metadata |
| HostRootDefaultPEP | Appends the default path to the host, not the PDP identifier | V04 (INFO) |
| NeverDefaultPEP | Never uses the default paths | V03, V04 (INFO) |
| FallbackOnAnyFailurePEP | Treats a timeout, a dropped connection or `5xx` as no metadata | V05, V06, V07, V12 |
| FallbackOnInvalidMetadataPEP | Treats invalid metadata as no metadata | V08, V09, V10 |
| NoIdentifierCheckPEP | Uses metadata whose `policy_decision_point` does not match | V10 |
| ForgetsOn404PEP | Treats a `404` as no metadata after it has retrieved metadata | V11, V14 |
| IgnoresExpectationPEP | Ignores its configuration to expect metadata | V13 |
| PerProcessStatePEP | Keeps retrieved state in its own process only | V14 |
| DefaultForMissingEndpointPEP | Calls the default path for an API the metadata omits | V02 |

## Vector format

A vector file is a JSON object with a `vectors` array. Each vector has:

- `id`, `rule`, `title`;
- `severity`: `fail`, or `info` for a SHOULD;
- optional `identifier_path`: a path for the PDP identifier, such as `/tenant1`;
- optional `expect_metadata` (default `false`): the PEP is configured to expect metadata;
- optional `shared_state` (default `false`): all PEP instances in the vector share their state;
- `phases`: run in order. Each phase has:
  - `metadata`: how the mock answers the metadata request. One of `valid`, `404`, `timeout`, `connection_failure`, `5xx`, `invalid_json`, `missing_required` or `identifier_mismatch`;
  - optional `omit`: APIs whose endpoint parameter valid metadata leaves out;
  - `call`: the API the PEP is asked to call. One of `evaluation`, `evaluations`, `subject_search`, `resource_search` or `action_search`;
  - optional `instance` (default `A`): which PEP instance makes the call;
  - optional `refresh`: whether the PEP must retrieve metadata again first;
  - optional `expect`: one of `published`, `default`, `no_default` or `no_request`. A phase without one only sets up state.

Contributions of vectors are welcome as pull requests to `vectors/`. If a file uses a different format, open the pull request anyway, and the runner will be adapted to it.

## Testing a real PEP

The runner takes a factory that returns an adapter with two methods:

- `call(api)` makes the API request, or raises `harness.pep.PEPError` when it makes none;
- `force_metadata_refresh()` makes the next call retrieve the metadata again.

Point the PEP at the mock PDP's identifier, and share or separate its state between instances as the vector asks. No adapters for real PEPs are included yet.

## Scope and limits

- Non-normative. A run is not a conformance result.
- The mock speaks plain HTTP on 127.0.0.1, while the text requires the `https` scheme for the PDP identifier. The reference PEP relaxes its `https` check only when the runner tells it to.
- Signed metadata is not covered.

## License

Apache License 2.0. See `LICENSE`.
