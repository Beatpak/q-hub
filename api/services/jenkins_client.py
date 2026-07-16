"""기존 Jenkins의 REST API를 호출해 Job을 트리거하고 상태/결과를 조회한다.
크리덴셜(JENKINS_URL/USER/TOKEN)은 백엔드 환경변수로만 관리한다 — 웹/DB에 저장하지 않는다.
"""
import httpx

from config import settings


class JenkinsClientError(RuntimeError):
    pass


class JenkinsClient:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        if not settings.jenkins_url:
            raise JenkinsClientError("JENKINS_URL이 설정되지 않았습니다.")
        self.base_url = settings.jenkins_url.rstrip("/")
        self.auth = (settings.jenkins_user, settings.jenkins_token) if settings.jenkins_user else None
        self._transport = transport  # 테스트에서 MockTransport 주입용

    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=self.base_url, auth=self.auth, timeout=15.0, transport=self._transport)

    def _crumb_headers(self, client: httpx.Client) -> dict[str, str]:
        try:
            resp = client.get("/crumbIssuer/api/json")
            resp.raise_for_status()
            data = resp.json()
            return {data["crumbRequestField"]: data["crumb"]}
        except httpx.HTTPStatusError:
            return {}  # crumb(CSRF 보호)가 비활성화된 Jenkins

    def trigger_build(self, job_name: str, params: dict[str, str]) -> int | None:
        """buildWithParameters 호출 후 큐 아이템 ID를 반환한다."""
        with self._client() as client:
            headers = self._crumb_headers(client)
            resp = client.post(f"/job/{job_name}/buildWithParameters", params=params, headers=headers)
            resp.raise_for_status()
            location = resp.headers.get("Location", "")
            try:
                return int(location.rstrip("/").split("/")[-1])
            except (ValueError, IndexError):
                return None

    def get_queue_item(self, queue_id: int) -> dict:
        with self._client() as client:
            resp = client.get(f"/queue/item/{queue_id}/api/json")
            resp.raise_for_status()
            return resp.json()

    def get_build_status(self, job_name: str, build_number: int) -> dict:
        with self._client() as client:
            resp = client.get(f"/job/{job_name}/{build_number}/api/json")
            resp.raise_for_status()
            return resp.json()

    def get_test_report(self, job_name: str, build_number: int) -> dict | None:
        with self._client() as client:
            resp = client.get(f"/job/{job_name}/{build_number}/testReport/api/json")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()
