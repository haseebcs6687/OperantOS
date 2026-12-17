"""Capture portfolio screenshots of the running OperantOS UI at 1440x900.

Prerequisites:
    - OperantOS backend running on http://localhost:8000
    - OperantOS frontend running on http://localhost:3000
    - Python `playwright` package installed

Run from repo root:
    python docs/scripts/capture_screenshots.py
"""

from pathlib import Path
from playwright.sync_api import Page, sync_playwright

BASE_URL = "http://localhost:3000"
OUT_DIR = Path(__file__).resolve().parents[1] / "screenshots"


def _launch_browser(p):
    for kwargs in (
        {"headless": True},
        {"headless": True, "channel": "chrome"},
        {"headless": True, "channel": "msedge"},
    ):
        try:
            return p.chromium.launch(**kwargs)
        except Exception:
            continue
    raise RuntimeError(
        "No Chromium/Chrome/Edge browser available for Playwright."
    )


def _settle(page: Page, wait_ms: int = 700) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(wait_ms)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = _launch_browser(p)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
        )
        page = context.new_page()

        # 1. Login page
        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.wait_for_selector("input[type='email']")
        _settle(page, 400)
        page.screenshot(path=str(OUT_DIR / "01_login.png"))

        # 2. Authenticate with demo admin credentials
        page.fill("input[type='email']", "admin@operantos.ai")
        page.fill("input[type='password']", "OperantOS!2026")
        page.click("button[type='submit']")
        page.wait_for_url(f"{BASE_URL}/", timeout=15000)
        page.wait_for_selector("text=Command Overview", timeout=15000)
        _settle(page, 900)
        page.screenshot(path=str(OUT_DIR / "02_overview.png"))

        # 3. Tasks & Projects
        page.goto(f"{BASE_URL}/tasks", wait_until="networkidle")
        page.wait_for_selector("text=Projects & Tasks", timeout=15000)
        page.wait_for_selector("text=Audit production IAM policies", timeout=15000)
        _settle(page, 700)
        page.screenshot(path=str(OUT_DIR / "03_tasks.png"))

        # 4. Approvals Inbox (live pending Decision Card)
        page.goto(f"{BASE_URL}/approvals", wait_until="networkidle")
        page.wait_for_selector("text=Approvals Inbox", timeout=15000)
        page.wait_for_selector("button:has-text('Approve')", timeout=15000)
        _settle(page, 700)
        page.screenshot(path=str(OUT_DIR / "04_approvals.png"))

        # 5. Workflows (4-step progression bar)
        page.goto(f"{BASE_URL}/workflows", wait_until="networkidle")
        page.wait_for_selector("text=Workflow Runs", timeout=15000)
        page.wait_for_selector("text=Validate Input", timeout=15000)
        _settle(page, 700)
        page.screenshot(path=str(OUT_DIR / "05_workflows.png"))

        # 6. Agents & Tool Registry (Agent Native view)
        page.goto(f"{BASE_URL}/agents", wait_until="networkidle")
        page.wait_for_selector("text=Agents & Tool Registry", timeout=15000)
        page.wait_for_selector("text=OpsCopilot-Alpha", timeout=15000)
        # Switch to Agent Native mode in top bar to showcase Tool Registry + Dual-Mode Switcher
        page.click("button:has-text('Agent Native')")
        page.wait_for_selector("text=Execute Tool", timeout=15000)
        _settle(page, 700)
        page.screenshot(path=str(OUT_DIR / "06_agents_tools.png"))

        # Switch back to Human Operator mode for Audit Stream
        page.click("button:has-text('Human Operator')")
        page.goto(f"{BASE_URL}/audit", wait_until="networkidle")
        page.wait_for_selector("text=Immutable Audit Stream", timeout=15000)
        page.wait_for_selector("text=APPEND-ONLY", timeout=15000)
        _settle(page, 700)
        page.screenshot(path=str(OUT_DIR / "07_audit_stream.png"))

        browser.close()

    print(f"Captured 7 screenshots in {OUT_DIR}")


if __name__ == "__main__":
    main()
