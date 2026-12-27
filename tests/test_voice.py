"""Boundary tests for clio_schemas.voice route models, redaction, and serialization."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from clio_schemas import (
    VoiceKeyDeletedResponse,
    VoiceKeyRequest,
    VoiceKeySavedResponse,
    VoiceStatusResponse,
    VoiceTokenResponse,
)


def test_secret_fields_are_redacted_in_repr_and_str() -> None:
    key_secret = "xi_test_secret_key_do_not_leak"
    token_secret = "scribe_test_secret_token_do_not_leak"
    req = VoiceKeyRequest(key=key_secret)
    resp = VoiceTokenResponse(token=token_secret)

    for rendered in (repr(req), str(req), f"{req}", f"{req!r}"):
        assert key_secret not in rendered
        assert "***" in rendered

    for rendered in (repr(resp), str(resp), f"{resp}", f"{resp!r}"):
        assert token_secret not in rendered
        assert "***" in rendered


def test_validation_error_text_hides_input_and_extra_errors_omit_secrets() -> None:
    """``hide_input_in_errors`` suppresses human-readable text, not raw ``errors()`` input."""
    key_secret = "xi_test_secret_key_do_not_leak"
    token_secret = "scribe_test_secret_token_do_not_leak"

    with pytest.raises(ValidationError) as key_exc:
        VoiceKeyRequest.model_validate({"key": key_secret, "extra": True})
    assert key_secret not in str(key_exc.value)
    assert key_secret not in repr(key_exc.value.errors())

    with pytest.raises(ValidationError) as token_exc:
        VoiceTokenResponse.model_validate({"token": token_secret, "extra": True})
    assert token_secret not in str(token_exc.value)
    assert token_secret not in repr(token_exc.value.errors())

    with pytest.raises(ValidationError) as blank_key_exc:
        VoiceKeyRequest.model_validate({"key": "   "})
    assert "input_value" not in str(blank_key_exc.value)
    assert "must not be blank" in str(blank_key_exc.value)
    assert all("input" not in err for err in blank_key_exc.value.errors(include_input=False))

    with pytest.raises(ValidationError) as blank_token_exc:
        VoiceTokenResponse.model_validate({"token": "\t\n"})
    assert "input_value" not in str(blank_token_exc.value)
    assert "must not be blank" in str(blank_token_exc.value)
    assert all("input" not in err for err in blank_token_exc.value.errors(include_input=False))


def test_token_response_serializes_token_for_http_wire() -> None:
    token_value = "scribe_test_token_for_response"
    resp = VoiceTokenResponse(token=token_value)

    assert resp.model_dump(mode="json") == {"token": token_value}
    assert json.loads(resp.model_dump_json()) == {"token": token_value}
    assert VoiceTokenResponse.model_validate_json(resp.model_dump_json()) == resp


def test_voice_status_and_mutation_responses_enforce_strict_bools() -> None:
    assert VoiceStatusResponse(has_key=True).model_dump(mode="json") == {"has_key": True}
    assert VoiceKeySavedResponse(saved=True, has_key=True).model_dump(mode="json") == {
        "saved": True,
        "has_key": True,
    }
    assert VoiceKeyDeletedResponse(removed=False, has_key=False).model_dump(mode="json") == {
        "removed": False,
        "has_key": False,
    }

    with pytest.raises(ValidationError):
        VoiceStatusResponse.model_validate({"has_key": "true"})
    with pytest.raises(ValidationError):
        VoiceKeySavedResponse.model_validate({"saved": 1, "has_key": True})
    with pytest.raises(ValidationError):
        VoiceKeyDeletedResponse.model_validate({"removed": True, "has_key": 0})
