import os
import re

import pytest

SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "..", "artifacts", "screenshots")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        page = item.funcargs.get("page")
        if page is not None:
            os.makedirs(SCREENSHOT_DIR, exist_ok=True)
            match = re.search(r"(tc_\d+)", item.name)
            slug = match.group(1) if match else item.name
            path = os.path.join(SCREENSHOT_DIR, f"{slug}.png")
            try:
                page.screenshot(path=path)
            except Exception:
                pass
