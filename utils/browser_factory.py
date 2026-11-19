"""Playwright browser creation in one place for local and CI runs."""

from __future__ import annotations

from playwright.sync_api import Browser, Playwright

from utils.config import Config

VIEWPORT = {"width": 1440, "height": 1000}
_ALIASES = {"chrome": "chromium", "chromium": "chromium", "firefox": "firefox", "webkit": "webkit", "safari": "webkit"}


def launch_browser(playwright: Playwright, settings: Config) -> Browser:
    name = _ALIASES.get(settings.browser)
    if not name:
        raise ValueError(f"Unsupported browser: {settings.browser!r}. Use chromium, firefox or webkit.")
    return getattr(playwright, name).launch(headless=settings.headless, slow_mo=settings.slow_mo)
