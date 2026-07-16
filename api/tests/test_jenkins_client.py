import json

import httpx
import pytest

from services.jenkins_client import JenkinsClient, JenkinsClientError


def _fake_jenkins_handler(requests_log: list):
    def handler(request: httpx.Request) -> httpx.Response:
        requests_log.append(request)
        path = request.url.path

        if path == "/crumbIssuer/api/json":
            return httpx.Response(200, json={"crumbRequestField": "Jenkins-Crumb", "crumb": "abc123"})

        if path == "/job/qa-web-e2e/buildWithParameters":
            assert request.headers.get("Jenkins-Crumb") == "abc123"
            return httpx.Response(201, headers={"Location": "http://jenkins.local/queue/item/42/"})

        if path == "/job/qa-web-e2e/17/api/json":
            return httpx.Response(200, json={"building": False, "result": "SUCCESS"})

        if path == "/job/qa-web-e2e/17/testReport/api/json":
            return httpx.Response(200, json={"passCount": 5, "failCount": 1})

        if path == "/job/qa-web-e2e/999/testReport/api/json":
            return httpx.Response(404)

        return httpx.Response(404)

    return handler


def _client(requests_log: list, monkeypatch) -> JenkinsClient:
    monkeypatch.setattr("services.jenkins_client.settings.jenkins_url", "http://jenkins.local")
    monkeypatch.setattr("services.jenkins_client.settings.jenkins_user", "qhub")
    monkeypatch.setattr("services.jenkins_client.settings.jenkins_token", "token")
    transport = httpx.MockTransport(_fake_jenkins_handler(requests_log))
    return JenkinsClient(transport=transport)


def test_trigger_build_sends_crumb_and_parses_queue_id(monkeypatch):
    requests_log: list = []
    client = _client(requests_log, monkeypatch)

    queue_id = client.trigger_build("qa-web-e2e", {"RUN_ID": "1", "FRAMEWORK": "playwright-pytest"})

    assert queue_id == 42
    crumb_req, build_req = requests_log
    assert crumb_req.url.path == "/crumbIssuer/api/json"
    assert build_req.url.path == "/job/qa-web-e2e/buildWithParameters"
    assert "RUN_ID=1" in str(build_req.url.query, "utf-8") or b"RUN_ID=1" in build_req.url.query


def test_get_build_status(monkeypatch):
    client = _client([], monkeypatch)
    status = client.get_build_status("qa-web-e2e", 17)
    assert status["result"] == "SUCCESS"


def test_get_test_report_returns_none_on_404(monkeypatch):
    client = _client([], monkeypatch)
    assert client.get_test_report("qa-web-e2e", 999) is None


def test_get_test_report_returns_data(monkeypatch):
    client = _client([], monkeypatch)
    report = client.get_test_report("qa-web-e2e", 17)
    assert report["failCount"] == 1


def test_missing_jenkins_url_raises(monkeypatch):
    monkeypatch.setattr("services.jenkins_client.settings.jenkins_url", None)
    with pytest.raises(JenkinsClientError):
        JenkinsClient()
