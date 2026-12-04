from apps.authentication.domain.codes import compute_hash, generate_code, hashes_match


def test_generated_codes_are_digits_of_the_requested_length():
    for _ in range(50):
        code = generate_code(6)
        assert len(code) == 6
        assert code.isdigit()


def test_hash_depends_on_the_key_and_every_binding_field():
    base = {
        "key": "k",
        "challenge_id": "c",
        "application_id": "a",
        "purpose": "login",
        "kind": "email",
        "value": "x@y.z",
        "code": "123456",
    }
    reference = compute_hash(**base)

    assert compute_hash(**base) == reference
    assert hashes_match(reference, compute_hash(**base))
    changes = {
        "key": "k2",
        "challenge_id": "c2",
        "application_id": "a2",
        "purpose": "registration",
        "kind": "phone",
        "value": "other",
        "code": "654321",
    }
    for field, other in changes.items():
        assert compute_hash(**{**base, field: other}) != reference
