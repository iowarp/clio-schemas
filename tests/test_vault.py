"""Boundary tests for clio_schemas.vault secret models, redaction, and errors."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from clio_schemas import (
    AmbiguousAccount,
    ApiKey,
    Bearer,
    Bundle,
    ConsentRequired,
    Credential,
    CredentialExpired,
    CredentialLocationInfo,
    CredentialMissing,
    CredentialSwarmInfo,
    KeyPair,
    Password,
    Renewal,
    RenewalFailed,
    SignedInOrigin,
    SignInRequired,
    SwarmOff,
    Upkeep,
    VaultError,
    VaultIdentity,
)


def test_secret_repr_never_leaks_secret_values() -> None:
    bearer = Bearer(token="tok_secret_value", extra={"id_token": "id_secret_value"})
    api_key = ApiKey(key="ak_secret_value")
    key_pair = KeyPair(
        access_key_id="akia_secret_value",
        secret_access_key="sk_secret_value",
        session_token="st_secret_value",
        region="us-east-1",
    )
    password = Password(username="alice", password="pw_secret_value", host="db.example.org")
    renewal = Renewal(
        refresh_token="rt_secret_value",
        token_endpoint="https://auth.example.org/token",
        client_id="clio-cli",
        client_secret="cs_secret_value",
    )

    assert "tok_secret_value" not in repr(bearer)
    assert "id_secret_value" not in repr(bearer)
    assert "ak_secret_value" not in repr(api_key)
    assert "akia_secret_value" not in repr(key_pair)
    assert "sk_secret_value" not in repr(key_pair)
    assert "st_secret_value" not in repr(key_pair)
    assert "pw_secret_value" not in repr(password)
    assert "alice" in repr(password)
    assert "rt_secret_value" not in repr(renewal)
    assert "cs_secret_value" not in repr(renewal)

    updated_at = datetime(2026, 12, 18, 12, 0, 0, tzinfo=UTC)
    cred = Credential(
        id="github/octocat",
        provider="github",
        kind="oauth_token",
        account="octocat",
        secret=bearer,
        renewal=renewal,
        upkeep=Upkeep.ITSELF,
        updated_at=updated_at,
        origin=SignedInOrigin(),
    )
    assert "tok_secret_value" not in repr(cred)
    assert "rt_secret_value" not in repr(cred)
    assert cred.secret_values() == {
        "tok_secret_value",
        "id_secret_value",
        "rt_secret_value",
        "cs_secret_value",
    }

    home = VaultIdentity(id="v_home", label="Laptop", role="home")
    bundle = Bundle(
        delegation_id="dlg_1",
        from_vault=home,
        lease_until=datetime(2026, 12, 19, 12, 0, 0, tzinfo=UTC),
        entries=[cred],
    )
    assert "tok_secret_value" not in repr(bundle)
    assert bundle.model_dump(mode="json", by_alias=True)["schema"] == "clio.vault.bundle/v1"


def test_credential_utc_datetime_normalization_and_bundle_lease_guard() -> None:
    cred = Credential.model_validate(
        {
            "id": "anthropic/default",
            "provider": "anthropic",
            "kind": "api_key",
            "secret": {"type": "api_key", "key": "sk-ant-test"},
            "upkeep": "nothing",
            "expires_at": datetime(2026, 12, 19, 2, 0, 0, tzinfo=timezone(timedelta(hours=2))),
            "updated_at": "2026-12-18T12:00:00Z",
            "origin": {"kind": "signed_in"},
        }
    )
    dumped = cred.model_dump(mode="json")
    assert dumped["expires_at"] == "2026-12-19T00:00:00Z"
    assert dumped["updated_at"] == "2026-12-18T12:00:00Z"

    home = VaultIdentity(id="v_home", label="Laptop", role="home")
    with pytest.raises(ValidationError):
        Bundle(delegation_id="dlg_missing_lease", from_vault=home)


def test_vault_error_subclasses_produce_typed_payloads() -> None:
    home = VaultIdentity(id="v_home", label="Laptop", role="home")
    cases: list[tuple[type[VaultError], str]] = [
        (CredentialMissing, "credential_missing"),
        (CredentialExpired, "credential_expired"),
        (SignInRequired, "sign_in_required"),
        (ConsentRequired, "consent_required"),
        (RenewalFailed, "renewal_failed"),
        (AmbiguousAccount, "ambiguous_account"),
        (SwarmOff, "swarm_off"),
    ]
    for cls, expected_code in cases:
        err = cls(
            "github",
            "action required",
            account="octocat",
            home_vaults=(home,),
            accounts=("octocat", "work"),
            manage_url="https://github.com/settings/tokens",
        )
        assert err.code == expected_code
        payload = err.to_payload()
        assert payload.code == expected_code
        assert payload.provider == "github"
        assert payload.accounts == ["octocat", "work"]
        assert payload.home_vaults == [home]


def test_credential_location_info_accepts_swarm_metadata() -> None:
    loc = CredentialLocationInfo(
        backend="os_keyring",
        store_label="macOS Keychain",
        swarm=CredentialSwarmInfo(
            provider_id="github",
            provider_title="GitHub",
            state="renews_itself",
        ),
    )
    assert loc.swarm is not None
    assert loc.swarm.state == "renews_itself"
