import pytest

from apps.applications.domain.api_keys import generate_key, hash_key, hashes_match, parse_key


def test_generated_keys_carry_a_kind_tag_a_prefix_and_a_secret():
    for kind, tag in (("publishable", "pk"), ("secret", "sk")):
        key, prefix = generate_key(kind)
        tag_part, prefix_part, secret_part = key.split("_")

        assert tag_part == tag
        assert prefix_part == prefix
        assert len(prefix) == 12 and len(secret_part) == 48
        assert parse_key(key) == (kind, prefix)


def test_malformed_keys_are_rejected():
    for raw in ["", "nonsense", "pk_only", "xx_abc_def", "sk__secret", "sk_a_b_c"]:
        with pytest.raises(ValueError):
            parse_key(raw)


def test_the_stored_hash_depends_on_the_secret_hmac_key():
    key, _ = generate_key("secret")
    first = hash_key(hmac_key="k1", raw=key)

    assert hashes_match(first, hash_key(hmac_key="k1", raw=key))
    assert not hashes_match(first, hash_key(hmac_key="k2", raw=key))
    assert key not in first
