"""Canonical wire contracts for browser voice dictation HTTP routes.

Shared between clio-agent and gact-tui for:

- ``GET /v1/voice`` -> :class:`VoiceStatusResponse`
- ``PUT /v1/voice/key`` -> accepts :class:`VoiceKeyRequest`, returns
  :class:`VoiceKeySavedResponse`
- ``DELETE /v1/voice/key`` -> returns :class:`VoiceKeyDeletedResponse`
- ``POST /v1/voice/token`` -> returns :class:`VoiceTokenResponse`

Secret-bearing models (:class:`VoiceKeyRequest`, :class:`VoiceTokenResponse`)
redact their values in ``repr()`` and ``str()``, and enable
``hide_input_in_errors=True`` to suppress ``input_value`` in human-readable
``ValidationError`` text (``str(exc)``), while keeping JSON serialization
intact for the wire contract. ``hide_input_in_errors=True`` does not strip raw
structured ``ValidationError.errors()`` ``input`` entries; callers rendering
structured errors handle transport redaction separately.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _VoiceContract(BaseModel):
    """Immutable strict wire contract for browser voice dictation routes."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        hide_input_in_errors=True,
    )


class VoiceStatusResponse(_VoiceContract):
    """Response payload for ``GET /v1/voice``."""

    has_key: bool = Field(
        description="Whether an ElevenLabs voice API key is currently stored.",
    )


class VoiceKeyRequest(_VoiceContract):
    """Request payload for ``PUT /v1/voice/key``."""

    key: str = Field(
        min_length=1,
        repr=False,
        description="ElevenLabs API key to verify and store.",
    )

    @field_validator("key")
    @classmethod
    def _reject_blank_key(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("API key must not be blank")
        return value

    def __repr__(self) -> str:
        return f"{type(self).__name__}(key='***')"

    def __str__(self) -> str:
        return "key='***'"


class VoiceKeySavedResponse(_VoiceContract):
    """Response payload for ``PUT /v1/voice/key``."""

    saved: bool = Field(
        description="Whether the ElevenLabs API key was saved.",
    )
    has_key: bool = Field(
        description="Whether an ElevenLabs voice API key is currently stored.",
    )


class VoiceKeyDeletedResponse(_VoiceContract):
    """Response payload for ``DELETE /v1/voice/key``."""

    removed: bool = Field(
        description="Whether an existing ElevenLabs API key was removed.",
    )
    has_key: bool = Field(
        description="Whether an ElevenLabs voice API key is currently stored.",
    )


class VoiceTokenResponse(_VoiceContract):
    """Response payload for ``POST /v1/voice/token``."""

    token: str = Field(
        min_length=1,
        repr=False,
        description="Single-use ElevenLabs realtime_scribe token.",
    )

    @field_validator("token")
    @classmethod
    def _reject_blank_token(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Token must not be blank")
        return value

    def __repr__(self) -> str:
        return f"{type(self).__name__}(token='***')"

    def __str__(self) -> str:
        return "token='***'"


__all__ = [
    "VoiceKeyDeletedResponse",
    "VoiceKeyRequest",
    "VoiceKeySavedResponse",
    "VoiceStatusResponse",
    "VoiceTokenResponse",
]
