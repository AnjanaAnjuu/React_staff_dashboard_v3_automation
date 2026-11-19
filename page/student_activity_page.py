"""Page object for a student's Student Activities: /students/<id>/activities.

v3 (Nov 2026): h1 "Student Activities", "What EPS<id> did in the app, newest
first.", Back link to /students/<id>. Filters: "Dates" range picker (default
the last 30 days, future days disabled, at most 31 days - the API answers
range_too_long otherwise) and "Tags" (a menu of activity types). URL
?from=YYYY-MM-DD&to=YYYY-MM-DD&tag=<tag>. Table WHEN, ACTIVITY (a readable
tag such as "User login" over the activity text), 50 rows per page.

Old dashboard (/staff-dashboard/user/activities/<id>/): From and To date
boxes, a "Tag" select with raw tags (user_login ...), Filter button; two
columns, every row on one page.

Read-only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.children.length >= 2)
  .map(tr => {
    const cell = tr.children[1];
    const label = cell.querySelector('[data-slot=badge]');
    const lines = cell.innerText.split('\\n').map(s => s.trim()).filter(Boolean);
    const kind = label ? label.innerText.trim() : (lines[0] || '');
    // The type is the first line; the rest is the text (which can repeat
    // the type, e.g. 'Profile avatar updated').
    return {when: tr.children[0].innerText.trim(), kind, text: lines.slice(1).join(' ')};
  })
"""


def readable(tag: str) -> str:
    """'user_login' -> 'User login' (how v3 shows a tag)."""
    words = tag.replace("_", " ").strip()
    return words[:1].upper() + words[1:]


@dataclass(frozen=True)
class Activity:
    when: str
    kind: str
    text: str

    @property
    def at(self) -> datetime:
        return datetime.strptime(self.when, "%d %b %Y, %I:%M %p")


class StudentActivityPage(BasePage):
    HEADING = "xpath=//main//h1[normalize-space()='Student Activities']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Student Activities']/following-sibling::p[1]"
    BACK = "xpath=//main//a[normalize-space()='Back']"
    DATES = "xpath=//main//button[@id=//main//label[normalize-space()='Dates']/@for] | //main//label[normalize-space()='Dates']/following::button[1]"
    TAGS = "xpath=//main//label[normalize-space()='Tags']/following::button[1]"
    TAG_ITEMS = "[data-radix-popper-content-wrapper] [role='menuitemcheckbox']"
    CALENDAR = "[data-radix-popper-content-wrapper]"
    DAY_BUTTONS = "[data-radix-popper-content-wrapper] button[aria-label*=', 20']"
    HEADERS = "main table thead th"
    ROWS = "main table tbody tr"
    LIVE = "main [aria-live]"
    EMPTY = "xpath=//main//tbody//td[@colspan]"
    LOAD_ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"
    LOADING = "main [data-slot='list-loading']"
    NEXT_PAGE = "main button[aria-label='Next page']"
    PREVIOUS_PAGE = "main button[aria-label='Previous page']"
    FIRST_PAGE = "main button[aria-label='First page']"
    LAST_PAGE = "main button[aria-label='Last page']"

    EXPECTED_COLUMNS = ["WHEN", "ACTIVITY"]
    PAGE_SIZE = 50
    MAX_DAYS = 31
    DEFAULT_DAYS = 30

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")
        self.student_id = ""

    # ------------------------------------------------------------------ load
    def url(self, student_id: int | str, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v is not None})
        return f"{self.base_url}/students/{student_id}/activities" + (f"?{query}" if query else "")

    def open(self, student_id: int | str, **params) -> "StudentActivityPage":
        self.student_id = str(student_id)
        self.open_url(self.url(student_id, **params))
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "StudentActivityPage":
        def ready():
            if self.exists(self.LOAD_ERROR):
                return True
            content = self.exists(f"{self.ROWS} td:nth-child(2)") or self.exists(self.EMPTY)
            return content and not self.exists(self.LOADING)

        self.wait_until(ready, "Student activities did not finish loading")
        return self

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    # --------------------------------------------------------------- reading
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def back_href(self) -> str:
        return self.visible(self.BACK).get_attribute("href") or ""

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def dates_label(self) -> str:
        return self.text_of(self.DATES)

    def tags_label(self) -> str:
        return self.text_of(self.TAGS)

    def shown_range(self) -> tuple[date, date] | None:
        """(from, to) parsed from the Dates button: '20 Oct – 19 Nov 2026', or
        '18 Nov 2026' for a single day."""
        label = self.dates_label()
        single = re.fullmatch(r"(\d{1,2} \w{3} \d{4})", label)
        if single:
            day = datetime.strptime(single.group(1), "%d %b %Y").date()
            return day, day
        m = re.match(r"(\d{1,2}) (\w{3})(?: (\d{4}))? – (\d{1,2}) (\w{3}) (\d{4})", label)
        if not m:
            return None
        end = datetime.strptime(f"{m.group(4)} {m.group(5)} {m.group(6)}", "%d %b %Y").date()
        start_year = m.group(3) or m.group(6)
        start = datetime.strptime(f"{m.group(1)} {m.group(2)} {start_year}", "%d %b %Y").date()
        if start > end and not m.group(3):  # e.g. '20 Dec – 5 Jan 2027'
            start = start.replace(year=start.year - 1)
        return start, end

    def rows(self) -> list[Activity]:
        return [] if self.is_empty() else [Activity(**r) for r in self.js(_READ_ROWS_JS)]

    def is_empty(self) -> bool:
        return self.exists(self.EMPTY) and not self.exists(f"{self.ROWS} td:nth-child(2)")

    def empty_message(self) -> str:
        found = self.loc(self.EMPTY)
        return found.first.inner_text().strip() if found.count() else ""

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def showing(self) -> tuple[int, int, int] | None:
        m = re.search(r"Showing ([\d,]+)[–-]([\d,]+) of ([\d,]+)", self.live_text())
        return tuple(int(g.replace(",", "")) for g in m.groups()) if m else None

    def total(self) -> int:
        shown = self.showing()
        return shown[2] if shown else 0

    def is_enabled(self, selector: str) -> bool:
        found = self.loc(selector)
        return bool(found.count()) and found.first.is_enabled()

    # --------------------------------------------------------------- actions
    def _after(self, action) -> "StudentActivityPage":
        before = (self.current_url(), self.live_text())
        action()
        self.try_wait(lambda: (self.current_url(), self.live_text()) != before, self.timeout)
        return self.wait_until_loaded()

    def go_to(self, selector: str) -> "StudentActivityPage":
        return self._after(lambda: self.loc(selector).first.click())

    def all_rows(self) -> list[Activity]:
        rows = self.rows()
        while self.is_enabled(self.NEXT_PAGE):
            self.go_to(self.NEXT_PAGE)
            rows += self.rows()
        return rows

    def tag_options(self) -> list[str]:
        self.visible(self.TAGS).click()
        options = self.wait_until(lambda: [t.strip() for t in self.loc(self.TAG_ITEMS).all_inner_texts()] or False)
        self.press_escape()
        self.wait_until(lambda: not self.any_visible(self.TAG_ITEMS))
        return options

    def choose_tag(self, label: str) -> "StudentActivityPage":
        """Tick one tag in the Tags menu (by its readable label) and close it."""
        self.visible(self.TAGS).click()
        item = self.loc(self.TAG_ITEMS).filter(has_text=re.compile(rf"^\s*{re.escape(label)}\s*$")).first
        item.wait_for(state="visible")
        self._after(item.click)
        if self.any_visible(self.TAG_ITEMS):
            self.press_escape()
        return self.wait_until_loaded()

    def open_calendar(self) -> None:
        self.visible(self.DATES).click()
        self.wait_until(lambda: self.any_visible(self.DAY_BUTTONS), "Date picker did not open")

    def future_days_disabled(self) -> bool:
        """In the open calendar: is every day after today disabled?"""
        today = date.today()
        buttons = self.loc(self.DAY_BUTTONS)
        checked = 0
        for i in range(buttons.count()):
            label = buttons.nth(i).get_attribute("aria-label") or ""
            m = re.search(r"(\w+) (\d{1,2})(?:st|nd|rd|th), (\d{4})", label)
            if not m:
                continue
            day = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%B %d %Y").date()
            if day > today:
                checked += 1
                button = buttons.nth(i)
                if button.is_enabled() and button.get_attribute("aria-disabled") != "true":
                    return False
        return checked > 0 or today.day == 1  # nothing in the future on this month view

    def back(self) -> None:
        self.visible(self.BACK).click()
        self.wait_until(lambda: urlparse(self.current_url()).path.rstrip("/").endswith(f"/students/{self.student_id}"))


def default_range(today: date | None = None) -> tuple[date, date]:
    today = today or date.today()
    return today - timedelta(days=StudentActivityPage.DEFAULT_DAYS), today
