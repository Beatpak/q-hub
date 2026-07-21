import httpx
import pytest

from services.artifact_store import ArtifactStore, ArtifactStoreError


def test_upload_rejects_parent_path():
    store = ArtifactStore("https://example.supabase.co", "secret", "run-artifacts")
    with pytest.raises(ArtifactStoreError):
        store.upload("../secret.png", b"data", "image/png")


def test_signed_url_is_absolute(monkeypatch):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(200, json={"signedURL": "/object/sign/run-artifacts/file.png?token=x"}),
    )
    store = ArtifactStore("https://example.supabase.co", "secret", "run-artifacts")
    assert store.create_signed_url("file.png").startswith("https://example.supabase.co/storage/v1/")
