#!/usr/bin/env python3
"""Q-hub에서 scope에 해당하는 'ready' 상태 자동화 스크립트를 내려받아 실행 파일로 materialize하고,
JUnit 결과를 test_case_id로 되짚어갈 수 있도록 manifest.json을 만든다.
stdout에는 pytest/maestro에 그대로 넘길 파일 경로 목록을 공백으로 구분해 출력한다.
"""
import argparse
import json
import os
import urllib.request

QHUB_API = os.environ.get("QHUB_API", "http://localhost:8000")


def fetch_scripts(set_id: str) -> list[dict]:
    with urllib.request.urlopen(f"{QHUB_API}/scripts?set_id={set_id}") as resp:
        return json.load(resp)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--framework", required=True, choices=["playwright-pytest", "maestro"])
    parser.add_argument("--scope", required=True, help="scope.json 경로")
    parser.add_argument("--out-dir", default=".")
    parser.add_argument("--manifest", default="manifest.json")
    args = parser.parse_args()

    with open(args.scope) as f:
        scope = json.load(f)

    scripts: list[dict] = []
    for set_id in scope.get("set_ids", []):
        scripts.extend(fetch_scripts(set_id))

    scripts = [s for s in scripts if s["framework"] == args.framework and s["status"] == "ready"]

    tc_ids = set(scope.get("test_case_ids", []))
    if tc_ids:
        scripts = [s for s in scripts if s["test_case_id"] in tc_ids]

    subdir = "tests" if args.framework == "playwright-pytest" else "flows"
    ext = "py" if args.framework == "playwright-pytest" else "yaml"

    manifest: dict[str, dict] = {}
    paths: list[str] = []
    for s in scripts:
        file_path = s.get("file_path") or f"{args.framework}/tc_{s['test_case_no']:03d}.{ext}"
        rel_path = file_path.split("/", 1)[-1]
        full_path = os.path.join(args.out_dir, subdir, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w") as f:
            f.write(s["code"])
        paths.append(full_path)
        manifest[rel_path] = {"test_case_id": s["test_case_id"], "no": s["test_case_no"]}

    with open(args.manifest, "w") as f:
        json.dump(manifest, f)

    print(" ".join(paths))


if __name__ == "__main__":
    main()
