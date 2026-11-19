"""Page object for a student's Attended Exams: /students/<id>/exams.

v3 (Nov 2026): h1 "Attended Exams", "Exams EPS<id> has taken, newest first.",
a Back link to /students/<id>, and a table ATTENDED, EXAM (exam name with the
batch under it), QUESTIONS, RIGHT, WRONG, UNANSWERED, MARK, RANK. 50 rows per
page with First/Previous/Next/Last, a page box ("Page, 1 to 4") and rows per
page; URL ?page=&pageSize=. "Showing 1–50 of 176" in the live region. A
student with no exams: "This student hasn't attended any exams yet.".

Old dashboard (/staff-dashboard/user/exams/<id>/): one table with #, Exam,
Time, User, Phone, Right Answer, Wrong Answer, Unanswered, Mark, Rank, every
attempt on one page.

Read-only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.children.length >= 8)
  .map(tr => {
    const c = [...tr.children].map(td => td.innerText.trim());
    const lines = c[1].split('\\n').map(s => s.trim()).filter(Boolean);
    return {attended: c[0], exam: lines[0] || '', batch: lines.slice(1).join(' '),
            questions: c[2], right: c[3], wrong: c[4], unanswered: c[5], mark: c[6], rank: c[7]};
  })
"""


def to_int(text: str) -> int:
    return int(text.replace(",", ""))


@dataclass(frozen=True)
class Attempt:
    attended: str
    exam: str
    batch: str
    questions: str
    right: str
    wrong: str
    unanswered: str
    mark: str
    rank: str

    @property
    def attended_at(self) -> datetime:
        return datetime.strptime(self.attended, "%d %b %Y, %I:%M %p")

    def number(self, field: str) -> int | None:
        """The value as an int, or None when it isn't a number (e.g. '—')."""
        value = getattr(self, field)
        return to_int(value) if re.fullmatch(r"-?[\d,]+", value or "") else None

    @property
    def answered(self) -> int:
        return (self.number("right") or 0) + (self.number("wrong") or 0)

    @property
    def counted(self) -> int:
        """right + wrong + unanswered."""
        return self.answered + (self.number("unanswered") or 0)


class AttendedExamPage(BasePage):
    HEADING = "xpath=//main//h1[normalize-space()='Attended Exams']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Attended Exams']/following-sibling::p[1]"
    BACK = "xpath=//main//a[normalize-space()='Back']"
    HEADERS = "main table thead th"
    ROWS = "main table tbody tr"
    LIVE = "main [aria-live]"
    EMPTY = "xpath=//main//tbody//*[contains(normalize-space(),\"hasn't attended any exams\")]"
    LOAD_ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"
    LOADING = "main [data-slot='list-loading']"
    PAGE_INPUT = "main input[aria-label^='Page']"
    ROWS_PER_PAGE = "main button[role='combobox']"
    OPTION = "[role='option']"
    FIRST_PAGE = "main button[aria-label='First page']"
    PREVIOUS_PAGE = "main button[aria-label='Previous page']"
    NEXT_PAGE = "main button[aria-label='Next page']"
    LAST_PAGE = "main button[aria-label='Last page']"

    EXPECTED_COLUMNS = ["ATTENDED", "EXAM", "QUESTIONS", "RIGHT", "WRONG", "UNANSWERED", "MARK", "RANK"]
    EMPTY_TEXT = "This student hasn't attended any exams yet."
    DEFAULT_PAGE_SIZE = 50

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")
        self.student_id = ""

    # ------------------------------------------------------------------ load
    def url(self, student_id: int | str, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v is not None})
        return f"{self.base_url}/students/{student_id}/exams" + (f"?{query}" if query else "")

    def open(self, student_id: int | str, **params) -> "AttendedExamPage":
        self.student_id = str(student_id)
        self.open_url(self.url(student_id, **params))
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "AttendedExamPage":
        def ready():
            if self.exists(self.LOAD_ERROR):
                return True
            content = self.exists(f"{self.ROWS} td:nth-child(8)") or self.exists(self.EMPTY)
            return content and not self.exists(self.LOADING)

        self.wait_until(ready, "Attended exams did not finish loading")
        return self

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    # --------------------------------------------------------------- reading
    def shows_error(self) -> bool:
        return self.exists(self.LOAD_ERROR)

    def main_text(self) -> str:
        return self.visible("main").inner_text()

    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def back_href(self) -> str:
        return self.visible(self.BACK).get_attribute("href") or ""

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def rows(self) -> list[Attempt]:
        return [] if self.is_empty() else [Attempt(**r) for r in self.js(_READ_ROWS_JS)]

    def is_empty(self) -> bool:
        return self.exists(self.EMPTY)

    def empty_message(self) -> str:
        found = self.loc(self.EMPTY)
        return found.first.inner_text().strip() if found.count() else ""

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def showing(self) -> tuple[int, int, int] | None:
        """(first, last, total) from 'Showing 51–100 of 176'."""
        m = re.search(r"Showing ([\d,]+)[–-]([\d,]+) of ([\d,]+)", self.live_text())
        return (to_int(m.group(1)), to_int(m.group(2)), to_int(m.group(3))) if m else None

    def total(self) -> int:
        shown = self.showing()
        return shown[2] if shown else 0

    def page_count(self) -> int | None:
        label = self.loc(self.PAGE_INPUT)
        if not label.count():
            return None
        m = re.search(r"1 to (\d+)", label.first.get_attribute("aria-label") or "")
        return int(m.group(1)) if m else None

    def current_page(self) -> int:
        return int(self.loc(self.PAGE_INPUT).first.input_value() or "1")

    def is_enabled(self, selector: str) -> bool:
        found = self.loc(selector)
        return bool(found.count()) and found.first.is_enabled()

    # --------------------------------------------------------------- actions
    def _after(self, action) -> "AttendedExamPage":
        before = (self.current_url(), self.live_text())
        action()
        self.try_wait(lambda: (self.current_url(), self.live_text()) != before, self.timeout)
        return self.wait_until_loaded()

    def go_to(self, selector: str) -> "AttendedExamPage":
        return self._after(lambda: self.loc(selector).first.click())

    def rows_per_page_options(self) -> list[str]:
        self.visible(self.ROWS_PER_PAGE).click()
        options = self.wait_until(lambda: [t.strip() for t in self.loc(self.OPTION).all_inner_texts()] or False)
        self.press_escape()
        return options

    def set_rows_per_page(self, size: int) -> "AttendedExamPage":
        def pick():
            self.visible(self.ROWS_PER_PAGE).click()
            option = self.loc(self.OPTION).filter(has_text=re.compile(rf"^\s*{size}\s*$")).first
            option.wait_for(state="visible")
            option.click()

        return self._after(pick)

    def all_rows(self) -> list[Attempt]:
        """Every attempt, page by page (largest page size first)."""
        options = [int(o) for o in self.rows_per_page_options() if o.isdigit()]
        if options and max(options) != self.DEFAULT_PAGE_SIZE:
            self.set_rows_per_page(max(options))
        rows = self.rows()
        while self.is_enabled(self.NEXT_PAGE):
            self.go_to(self.NEXT_PAGE)
            rows += self.rows()
        return rows

    def back(self) -> None:
        self.visible(self.BACK).click()
        self.wait_until(lambda: urlparse(self.current_url()).path.rstrip("/").endswith(f"/students/{self.student_id}"))
