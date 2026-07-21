import posixpath
from dataclasses import dataclass

import httpx

from config import settings


class ArtifactStoreError(RuntimeError):
    pass


@dataclass(frozen=True)
class ArtifactStore:
    base_url: str
    secret_key: str
    bucket: str

    @classmethod
    def from_settings(cls) -> "ArtifactStore":
        if not settings.supabase_url or not settings.supabase_secret_key:
            raise ArtifactStoreError("Supabase Storage 설정이 필요합니다.")
        return cls(settings.supabase_url.rstrip("/"), settings.supabase_secret_key, settings.artifact_bucket)

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "apikey": self.secret_key,
            "Authorization": f"Bearer {self.secret_key}",
        }

    def upload(self, object_path: str, content: bytes, content_type: str) -> None:
        safe_path = posixpath.normpath(object_path).lstrip("/")
        if safe_path.startswith("../") or safe_path == "..":
            raise ArtifactStoreError("올바르지 않은 저장 경로입니다.")
        response = httpx.put(
            f"{self.base_url}/storage/v1/object/{self.bucket}/{safe_path}",
            headers={**self._headers, "Content-Type": content_type, "x-upsert": "true"},
            content=content,
            timeout=30,
        )
        if response.status_code >= 400:
            raise ArtifactStoreError(f"스크린샷 저장에 실패했습니다: {response.status_code}")

    def create_signed_url(self, object_path: str) -> str:
        response = httpx.post(
            f"{self.base_url}/storage/v1/object/sign/{self.bucket}/{object_path.lstrip('/')}",
            headers={**self._headers, "Content-Type": "application/json"},
            json={"expiresIn": settings.artifact_signed_url_ttl},
            timeout=10,
        )
        if response.status_code >= 400:
            raise ArtifactStoreError(f"스크린샷 URL 생성에 실패했습니다: {response.status_code}")
        signed = response.json().get("signedURL") or response.json().get("signedUrl")
        if not signed:
            raise ArtifactStoreError("스크린샷 URL 응답이 올바르지 않습니다.")
        return signed if signed.startswith("http") else f"{self.base_url}/storage/v1{signed}"
