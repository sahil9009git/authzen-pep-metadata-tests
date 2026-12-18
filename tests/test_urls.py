from harness.spec import default_url, is_default_path, metadata_url


def test_metadata_url_without_path():
    assert metadata_url("https://pdp.example.com") == \
        "https://pdp.example.com/.well-known/authzen-configuration"


def test_metadata_url_inserts_well_known_before_the_path():
    # The example in Obtaining Policy Decision Point Metadata.
    assert metadata_url("https://pdp.example.com/tenant1") == \
        "https://pdp.example.com/.well-known/authzen-configuration/tenant1"


def test_default_url_is_appended_to_the_identifier():
    assert default_url("https://pdp.example.com", "evaluation") == \
        "https://pdp.example.com/access/v1/evaluation"
    assert default_url("https://pdp.example.com/tenant1", "subject_search") == \
        "https://pdp.example.com/tenant1/access/v1/search/subject"


def test_is_default_path():
    assert is_default_path("/tenant1/access/v1/evaluations")
    assert not is_default_path("/pdp-api/evaluation")
