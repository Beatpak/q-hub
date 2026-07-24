"""JUnit XML(report.xml)을 콜백 summary와 동일한 형태의 dict로 변환한다.

jenkins/build_result_summary.py를 로컬 실행자용으로 각색한 버전.
"""
import os
import re
import xml.etree.ElementTree as ET

_NO_RE = re.compile(r"tc_(\d+)")


def parse_junit(junit_path: str, manifest_by_no: dict[int, dict], screenshots_dir: str) -> dict:
    """report.xml을 파싱해 {"status": ..., "results": [...]} summary를 만든다.

    manifest_by_no: 테스트케이스 번호(no) → {"test_case_id": ...} 매핑.
    screenshots_dir: 실패 스크린샷(tc_XXX.png)이 저장된 디렉터리.
    """
    results = []
    overall_failed = False

    if os.path.exists(junit_path):
        root = ET.parse(junit_path).getroot()
        for tc in root.iter("testcase"):
            m = _NO_RE.search(tc.get("name", ""))
            if not m:
                continue
            no = int(m.group(1))
            info = manifest_by_no.get(no)
            if not info:
                continue

            duration_ms = int(float(tc.get("time", "0")) * 1000)
            failure = tc.find("failure")
            error = tc.find("error")
            skipped = tc.find("skipped")

            error_log = None
            if failure is not None or error is not None:
                status = "fail"
                overall_failed = True
                node = failure if failure is not None else error
                error_log = ((node.get("message") or "") + "\n" + (node.text or "")).strip()
            elif skipped is not None:
                status = "skip"
            else:
                status = "pass"

            screenshot_path = None
            if status == "fail":
                candidate = os.path.join(screenshots_dir, f"tc_{no:03d}.png")
                if os.path.exists(candidate):
                    screenshot_path = candidate

            results.append(
                {
                    "test_case_id": info["test_case_id"],
                    "status": status,
                    "duration_ms": duration_ms,
                    "error_log": error_log,
                    "screenshot_path": screenshot_path,
                }
            )

    return {
        "status": "failed" if overall_failed else "passed",
        "results": results,
    }
