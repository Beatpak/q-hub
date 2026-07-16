#!/usr/bin/env python3
"""JUnit XML(report.xml)과 select_tests.py가 만든 manifest.json을 조합해
Q-hub 콜백(POST /runs/{id}/callback)에 보낼 result_summary.json을 만든다.
"""
import argparse
import json
import os
import re
import xml.etree.ElementTree as ET

_NO_RE = re.compile(r"tc_(\d+)")


def _load_manifest(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--junit", required=True)
    parser.add_argument("--manifest", default="manifest.json")
    parser.add_argument("--screenshots-dir", default="automation/artifacts/screenshots")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    manifest = _load_manifest(args.manifest)
    by_no = {v["no"]: v for v in manifest.values()}

    results = []
    overall_failed = False

    if os.path.exists(args.junit):
        root = ET.parse(args.junit).getroot()
        for tc in root.iter("testcase"):
            m = _NO_RE.search(tc.get("name", ""))
            if not m:
                continue
            no = int(m.group(1))
            info = by_no.get(no)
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
                candidate = os.path.join(args.screenshots_dir, f"tc_{no:03d}.png")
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

    summary = {
        "run_id": args.run_id,
        "status": "failed" if overall_failed else "passed",
        "results": results,
    }

    with open(args.out, "w") as f:
        json.dump(summary, f, ensure_ascii=False)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
