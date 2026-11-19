"""Log in by hand once and save the session for the tests.

    python3 -m utils.save_login

A browser window opens on the dashboard. Log in as usual; when the dashboard
shows, the session (cookies and local storage) is written to AUTH_STATE
(default .auth/staff_state.json). Test runs reuse it, so they need no
STAFF_USERNAME / STAFF_PASSWORD until the session expires.

The file holds a login token: keep it private and don't share or commit it.
"""

from __future__ import annotations

import os
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from utils.browser_factory import VIEWPORT
from utils.config import config

WAIT_SECONDS = 300


def _logged_in(page) -> bool:
    try:
        off_login = not urlparse(page.url).path.rstrip("/").endswith("/login")
        has_token = page.evaluate(
            "() => Object.keys(localStorage).some(k => /token/i.test(k) && localStorage.getItem(k))"
        )
        return off_login and has_token
    except Exception:  # page is navigating
        return False


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(viewport=VIEWPORT)
        page = context.new_page()
        page.goto(f"{config.base_url}/students", wait_until="domcontentloaded", timeout=60000)
        print(f"Log in in the browser window (waiting up to {WAIT_SECONDS // 60} minutes)...")
        end = time.monotonic() + WAIT_SECONDS
        while time.monotonic() < end:
            # After logging in the app may land on any page, so check for the
            # stored token and that we are off /login, twice, 2 s apart.
            if _logged_in(page):
                time.sleep(2)
                if _logged_in(page):
                    break
            time.sleep(1)
        else:
            raise SystemExit("Timed out waiting for the login. Nothing was saved.")
        os.makedirs(os.path.dirname(config.auth_state) or ".", exist_ok=True)
        state = context.storage_state()
        if not state["cookies"] and not any(o["localStorage"] for o in state["origins"]):
            raise SystemExit("The dashboard showed, but no login was stored. Nothing was saved.")
        context.storage_state(path=config.auth_state)
        os.chmod(config.auth_state, 0o600)
        print(f"Saved the login session to {config.auth_state}")
        browser.close()


if __name__ == "__main__":
    main()
