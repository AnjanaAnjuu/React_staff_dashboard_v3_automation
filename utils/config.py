"""Environment-backed configuration for the UI test suite."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _as_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    base_url: str = os.getenv("BASE_URL", "https://staff-dashboard-v3.pages.dev")
    student_id: str = os.getenv("STUDENT_ID", "720134")
    browser: str = os.getenv("BROWSER", "chromium").lower()  # chromium, firefox or webkit
    headless: bool = _as_bool("HEADLESS", True)
    timeout: int = int(os.getenv("TIMEOUT", "20"))
    slow_mo: int = int(os.getenv("SLOW_MO", "0"))  # ms between actions, handy with HEADLESS=false
    username: str | None = os.getenv("STAFF_USERNAME")
    password: str | None = os.getenv("STAFF_PASSWORD")
    # Saved login session (cookies + local storage), reused so a run needs no password.
    auth_state: str = os.getenv("AUTH_STATE", ".auth/staff_state.json")

    @property
    def student_url(self) -> str:
        return os.getenv("STUDENT_URL", f"{self.base_url}/students/{self.student_id}")


config = Config()
