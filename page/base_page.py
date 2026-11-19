"""Base class with reusable Playwright page interactions.

Every page object wraps one Playwright ``Page``. Locators are Playwright
selector strings, e.g. ``"xpath=//main//h1"``, ``"main input[type='search']"``
or ``"#refund-amount"``.
"""

from __future__ import annotations

import time
from urllib.parse import urlparse
from typing import Any, Callable

from playwright.sync_api import Locator, Page


class LoginFailed(RuntimeError):
    """The login form did not accept the credentials."""


class WaitTimeout(AssertionError):
    """A condition did not become true in time."""


class BasePage:
    LOGIN_USERNAME = "input[name='username'], input[type='email']"

    def __init__(self, page: Page, timeout: int = 20) -> None:
        self.page = page
        self.timeout = timeout

    # ------------------------------------------------------------------ waits
    def wait_until(self, condition: Callable[[], Any], message: str = "", timeout: float | None = None,
                   interval: float = 0.25) -> Any:
        """Poll ``condition()`` until it returns something truthy, and return it."""
        end = time.monotonic() + (self.timeout if timeout is None else timeout)
        last_error: Exception | None = None
        while True:
            try:
                result = condition()
                if result:
                    return result
            except Exception as error:  # element replaced mid-check, etc.
                last_error = error
            if time.monotonic() >= end:
                detail = f" (last error: {last_error})" if last_error else ""
                raise WaitTimeout((message or "Condition was not met in time") + detail)
            time.sleep(interval)

    def try_wait(self, condition: Callable[[], Any], timeout: float) -> Any:
        """Like wait_until, but returns None instead of failing."""
        try:
            return self.wait_until(condition, timeout=timeout)
        except WaitTimeout:
            return None

    # -------------------------------------------------------------- locating
    def loc(self, selector: str) -> Locator:
        return self.page.locator(selector)

    def exists(self, selector: str) -> bool:
        return self.loc(selector).count() > 0

    def any_visible(self, selector: str) -> bool:
        locator = self.loc(selector)
        return any(locator.nth(i).is_visible() for i in range(locator.count()))

    def visible_items(self, selector: str) -> list[Locator]:
        locator = self.loc(selector)
        return [locator.nth(i) for i in range(locator.count()) if locator.nth(i).is_visible()]

    def texts(self, selector: str, visible_only: bool = True) -> list[str]:
        locator = self.loc(selector)
        out = []
        for i in range(locator.count()):
            item = locator.nth(i)
            if visible_only and not item.is_visible():
                continue
            text = item.inner_text().strip()
            if text:
                out.append(text)
        return out

    def visible(self, selector: str) -> Locator:
        first = self.loc(selector).first
        first.wait_for(state="visible", timeout=self.timeout * 1000)
        return first

    def text_of(self, selector: str) -> str:
        return self.visible(selector).inner_text().strip()

    # --------------------------------------------------------------- actions
    def open_url(self, url: str, attempts: int = 4) -> None:
        """Open ``url``. Brief network drops (Wi-Fi switching, DNS) are retried."""
        for attempt in range(1, attempts + 1):
            try:
                # "load" can hang on this app; each page waits for its own content instead.
                self.page.goto(url, wait_until="domcontentloaded", timeout=self.timeout * 1000)
                return
            except Exception as error:
                if "net::ERR_" not in str(error) or attempt == attempts:
                    raise
                time.sleep(5 * attempt)

    def click(self, selector: str) -> None:
        self.visible(selector).click(timeout=self.timeout * 1000)

    def type(self, selector: str, value: str, *, clear: bool = True) -> None:  # noqa: A003
        field = self.visible(selector)
        if clear:
            field.fill(value)
        else:
            field.press_sequentially(value)

    def js(self, script: str, arg: Any = None) -> Any:
        """Run a JavaScript function expression in the page, e.g. ``"() => document.title"``."""
        return self.page.evaluate(script, arg)

    def scroll_center(self, target: Locator) -> None:
        target.evaluate("el => el.scrollIntoView({block: 'center'})")

    def press_escape(self) -> None:
        self.page.keyboard.press("Escape")

    @property
    def url_now(self) -> str:
        return self.current_url()

    def current_url(self) -> str:
        """The address as the page itself sees it. Playwright's page.url can
        miss the app's in-page history updates in a long-lived shared page."""
        try:
            return self.page.evaluate("() => location.href")
        except Exception:  # page is navigating
            return self.page.url

    # ----------------------------------------------------------------- login
    def on_login_page(self) -> bool:
        """True while the login form is on screen at /login.

        Looks at the path only: after logging in the address can still
        mention /login in its query string (e.g. a return-to parameter).
        """
        return urlparse(self.page.url).path.rstrip("/").endswith("/login") and self.any_visible(self.LOGIN_USERNAME)

    def login_if_required(self, username: str | None, password: str | None) -> None:
        """Log in when a protected URL redirects to the login screen.

        The dashboard sends the user back to the requested page (``?next=``)
        after a successful login, so no extra navigation is needed here.
        """
        if not self.on_login_page():
            return
        if not username or not password:
            raise RuntimeError(
                "The dashboard redirected to login. Either run "
                "`python3 -m utils.save_login` once and log in by hand, or set "
                "STAFF_USERNAME and STAFF_PASSWORD."
            )
        self.visible(self.LOGIN_USERNAME).fill(username)
        self.loc("input[type='password']").first.fill(password)

        # Record what the server answers to the login request, for the error message.
        answers: list[str] = []

        def on_response(response):
            if response.request.method == "GET":
                return
            body = ""
            if response.status >= 400:  # never echo a successful reply: it holds the login token
                try:
                    body = response.text()[:200]
                except Exception:
                    pass
            answers.append(f"{response.request.method} {response.url} -> {response.status} {body}".strip())

        self.page.on("response", on_response)
        try:
            self.loc("button[type='submit']").first.click()
            self.wait_until(lambda: not self.on_login_page(), "still on the login page")
        except WaitTimeout:
            shown = self.texts("[role='alert'], [data-slot='field-error'], [data-sonner-toast], [aria-live], form p")
            shot = "reports/login_failed.png"
            try:
                self.page.screenshot(path=shot, full_page=True)
            except Exception:
                shot = "not saved"
            raise LoginFailed(
                f"Login as {username!r} failed: still on the login page after submitting. "
                f"Check STAFF_USERNAME / STAFF_PASSWORD (a placeholder like 'your-password' will not work). "
                f"Page says: {' | '.join(shown) or 'nothing'}. "
                f"Server answered: {' || '.join(answers) or 'no login request was sent'}. "
                f"Screenshot: {shot}"
            ) from None
        finally:
            self.page.remove_listener("response", on_response)

    def ensure_logged_in(self, ready_selector: str, username: str | None, password: str | None) -> bool:
        """Log in only if the app asks for it. Returns True if it logged in.

        The dashboard redirects to /login client-side, a moment after the page
        loads, so first wait until either the login form or the page itself
        (``ready_selector``) is on screen before deciding.
        """

        def settled():
            if self.on_login_page():
                return "login"
            if self.any_visible(ready_selector):
                return "ready"
            return False

        if self.wait_until(settled, "Neither the page nor the login form appeared") == "ready":
            return False
        self.login_if_required(username, password)
        return True

    @staticmethod
    def xpath_literal(value: str) -> str:
        """Quote ``value`` for use inside an XPath expression."""
        if "'" not in value:
            return f"'{value}'"
        if '"' not in value:
            return f'"{value}"'
        parts = value.split("'")
        return "concat(" + ", \"'\", ".join(f"'{part}'" for part in parts) + ")"
