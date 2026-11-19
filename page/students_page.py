"""Page objects for Students: the list at /students and the student profile.

The Add student dialog has its own page object in page/add_student_page.py.

Page layout (Nov 2026):

* Search box (searches name, phone, EPS ID, city, pincode) that filters as you
  type and saves the term in the URL as ``?q=``.
* Table: JOINED, UNIQUE ID, NAME, PHONE, CITY, PINCODE, REFERRED,
  PRIMARY COURSE, LEAD SCORE, DETAILS. JOINED, NAME and LEAD SCORE sort.
* Live text: "Showing 1–50 of 7,61,747" and "Page 1 of 15,235". While loading
  it starts with "Updating results."
* Pagination: First / Previous / Next / Last page buttons, Rows per page.
* URL state: q, page, sort (name, leadScore; joined is the default), dir=asc.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Locator, Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => {
  const headers = [...document.querySelectorAll('main table thead th')]
    .map(th => th.textContent.trim().toUpperCase());
  return [...document.querySelectorAll('main table tbody tr')]
    .filter(tr => tr.querySelector('a[href^="/students/"]'))
    .map(tr => {
      const row = {};
      [...tr.children].forEach((td, i) => { row[headers[i] || i] = td.textContent.trim(); });
      const link = tr.querySelector('a[href^="/students/"]');
      row.__href = link.getAttribute('href');
      row.__label = link.getAttribute('aria-label') || '';
      return row;
    });
}
"""

_OVERFLOW_JS = """
() => {
  const t = document.querySelector('main table');
  const box = (t.closest('[data-slot=table-container]') || t.parentElement).getBoundingClientRect();
  return {
    hidden: [...t.tHead.rows[0].cells]
      .filter(c => c.getBoundingClientRect().right > box.right + 1)
      .map(c => c.textContent.trim().toUpperCase()),
    pageScrolls: document.documentElement.scrollWidth > window.innerWidth,
  };
}
"""

INDIAN_NUMBER = r"[\d,]+"


def to_int(text: str) -> int:
    """'7,61,747' -> 761747, '-49' -> -49."""
    return int(text.replace(",", ""))


@dataclass(frozen=True)
class StudentRow:
    joined: str
    eps_id: str
    name: str
    phone: str
    city: str
    pincode: str
    referred: str
    primary_course: str
    lead_score: str
    href: str
    details_label: str

    @classmethod
    def from_cells(cls, c: dict) -> "StudentRow":
        return cls(
            joined=c.get("JOINED", ""),
            eps_id=c.get("UNIQUE ID", ""),
            name=c.get("NAME", ""),
            phone=c.get("PHONE", ""),
            city=c.get("CITY", ""),
            pincode=c.get("PINCODE", ""),
            referred=c.get("REFERRED", ""),
            primary_course=c.get("PRIMARY COURSE", ""),
            lead_score=c.get("LEAD SCORE", ""),
            href=c["__href"],
            details_label=c["__label"],
        )

    @property
    def joined_at(self) -> datetime:
        return datetime.strptime(self.joined, "%d %b %Y, %I:%M %p")

    @property
    def student_id(self) -> str:
        return self.href.rstrip("/").rsplit("/", 1)[-1]

    @property
    def phone_digits(self) -> str:
        return re.sub(r"\D", "", self.phone)


class StudentsPage(BasePage):
    PATH = "/students"

    SEARCH = "main input[type='search']"
    LIVE = "main [aria-live]"
    TABLE = "main table"
    HEADERS = "main table thead th"
    DETAILS_LINKS = "main table tbody a[href^='/students/']"
    EMPTY_STATE = "xpath=//main//tbody//*[starts-with(normalize-space(), 'No students')]"
    LOADING = "main [data-slot='list-loading']"
    LOAD_ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"
    ROWS_PER_PAGE = "main button[role='combobox']"
    OPTION = "[role='option']"
    FIRST_PAGE = "main button[aria-label='First page']"
    PREVIOUS_PAGE = "main button[aria-label='Previous page']"
    NEXT_PAGE = "main button[aria-label='Next page']"
    LAST_PAGE = "main button[aria-label='Last page']"

    EXPECTED_COLUMNS = [
        "JOINED", "UNIQUE ID", "NAME", "PHONE", "CITY", "PINCODE",
        "REFERRED", "PRIMARY COURSE", "LEAD SCORE", "DETAILS",
    ]

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v is not None})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "StudentsPage":
        self.open_url(self.url(**params))
        return self

    def open_raw(self, query: str) -> "StudentsPage":
        """Open with a query string exactly as given, e.g. 'page=0'."""
        self.open_url(f"{self.base_url}{self.PATH}?{query}")
        return self

    def is_busy(self) -> bool:
        if self.exists(self.LOADING):
            return True
        return "Updating results" in self.live_text()

    def wait_until_loaded(self) -> "StudentsPage":
        """Wait until the table shows rows or the empty state, and loading ends."""

        def ready():
            if self.exists(self.LOAD_ERROR):
                return True
            has_content = self.exists(self.DETAILS_LINKS) or self.exists(self.EMPTY_STATE)
            return has_content and not self.is_busy()

        self.wait_until(ready, "Students list did not finish loading")
        if self.exists(self.LOAD_ERROR):
            raise AssertionError(f"Students page shows \"This page couldn't load\" at {self.page.url}")
        return self

    def _after(self, action) -> "StudentsPage":
        """Run an action that reloads the list and wait for the new results."""
        before = (self.page.url, self.live_text())
        action()
        # Nothing may change, e.g. clicking the current sort again.
        self.try_wait(lambda: (self.page.url, self.live_text()) != before or self.is_busy(), self.timeout)
        return self.wait_until_loaded()

    # --------------------------------------------------------------- reading
    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}

    def _headers(self) -> list[Locator]:
        headers = self.loc(self.HEADERS)
        return [headers.nth(i) for i in range(headers.count())]

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def sortable_columns(self) -> list[str]:
        return [h.inner_text().strip().upper() for h in self._headers() if h.locator("button").count()]

    def sort_state(self) -> dict[str, str]:
        """{'JOINED': 'descending'} for the column that is currently sorted."""
        state = {}
        for h in self._headers():
            sort = h.get_attribute("aria-sort")
            if sort in ("ascending", "descending"):
                state[h.inner_text().strip().upper()] = sort
        return state

    def rows(self) -> list[StudentRow]:
        for _ in range(3):
            try:
                return [StudentRow.from_cells(c) for c in self.js(_READ_ROWS_JS)]
            except Exception:  # page navigated mid-read
                continue
        return []

    def live_text(self) -> str:
        try:
            return " / ".join(self.texts(self.LIVE))
        except Exception:
            return ""

    def showing(self) -> tuple[int, int, int] | None:
        """(first, last, total) from 'Showing 51–100 of 7,61,747', or None."""
        m = re.search(rf"Showing (-?{INDIAN_NUMBER})[–-](-?{INDIAN_NUMBER}) of ({INDIAN_NUMBER})", self.live_text())
        return (to_int(m.group(1)), to_int(m.group(2)), to_int(m.group(3))) if m else None

    def total(self) -> int:
        shown = self.showing()
        return shown[2] if shown else 0

    def page_info(self) -> tuple[int, int] | None:
        m = re.search(rf"Page (-?{INDIAN_NUMBER}) of ({INDIAN_NUMBER})", self.live_text())
        return (to_int(m.group(1)), to_int(m.group(2))) if m else None

    def is_empty(self) -> bool:
        return self.exists(self.EMPTY_STATE)

    def empty_message(self) -> str:
        found = self.loc(self.EMPTY_STATE)
        return found.first.inner_text().strip() if found.count() else ""

    def search_value(self) -> str:
        return self.visible(self.SEARCH).input_value()

    def is_enabled(self, selector: str) -> bool:
        found = self.loc(selector)
        return bool(found.count()) and found.first.is_enabled()

    # --------------------------------------------------------------- actions
    def search(self, text: str) -> "StudentsPage":
        """Type a search term the way a user does and wait for the results."""
        self._after(lambda: self.type_without_waiting(text))
        # The search waits for typing to pause; make sure the URL caught up.
        expected = text.strip()
        self.wait_until(lambda: self.query_params().get("q", "").strip() == expected,
                        f"Search for {text!r} never reached the URL")
        if expected:
            # The URL changes before the table does; wait until the live text
            # names this term ("… matching “term”"), so old rows aren't read.
            wanted = " ".join(expected.split())
            self.wait_until(lambda: f"“{wanted}”" in " ".join(self.live_text().split()),
                            f"Results for {text!r} never appeared; live text: {self.live_text()!r}")
        return self.wait_until_loaded()

    def type_without_waiting(self, text: str) -> None:
        box = self.visible(self.SEARCH)
        box.click()
        box.fill("")
        if text:
            box.press_sequentially(text)

    def press_enter_in_search(self) -> "StudentsPage":
        return self._after(lambda: self.visible(self.SEARCH).press("Enter"))

    def sort_by(self, column: str) -> "StudentsPage":
        header = self.wait_until(
            lambda: next((h for h in self._headers() if h.inner_text().strip().upper() == column.upper()), False),
            f"No column {column!r}",
        )
        return self._after(lambda: self._click(header.locator("button").first))

    def go_to(self, selector: str) -> "StudentsPage":
        return self._after(lambda: self._click(self.loc(selector).first))

    def rows_per_page_options(self) -> list[str]:
        self._click(self.visible(self.ROWS_PER_PAGE))
        options = self.wait_until(lambda: [t.strip() for t in self.loc(self.OPTION).all_inner_texts()] or False)
        self.press_escape()
        self.wait_until(lambda: not self.exists(self.OPTION))
        return options

    def set_rows_per_page(self, size: int) -> "StudentsPage":
        def pick():
            self._click(self.visible(self.ROWS_PER_PAGE))
            option = self.loc(self.OPTION).filter(has_text=re.compile(rf"^\s*{size}\s*$")).first
            option.wait_for(state="visible")
            self._click(option)

        return self._after(pick)

    def open_details(self, index: int = 0) -> "StudentProfilePage":
        link = self.loc(self.DETAILS_LINKS).nth(index)
        href = link.get_attribute("href") or ""
        target = href.split("?")[0].rstrip("/")

        def arrived():
            return urlparse(self.page.url).path.rstrip("/") == target

        self._click(link)
        if not self.try_wait(arrived, 5) and self.loc(self.DETAILS_LINKS).count() > index:
            # The click sometimes lands while the list re-renders and does
            # nothing; a DOM click on the same link follows it reliably.
            self.loc(self.DETAILS_LINKS).nth(index).evaluate("el => el.click()")
        self.wait_until(arrived, f"Details link did not open {href}; still on {self.page.url}")
        return StudentProfilePage(self.page, self.base_url, self.timeout).wait_until_loaded()

    def horizontal_overflow(self) -> dict:
        """Which columns are hidden to the right of the table's visible area."""
        return self.js(_OVERFLOW_JS)

    # --------------------------------------------------------------- helpers
    def _click(self, target: Locator) -> None:
        self.scroll_center(target)
        try:
            target.click(timeout=5000)
        except Exception:  # covered by the sticky header for a moment
            target.evaluate("el => el.click()")


class StudentProfilePage(BasePage):
    """Only what the list tests need from /students/<id>."""

    BREADCRUMB = "xpath=//main//a[normalize-space()='Students']"
    UNIQUE_ID = "xpath=//main//*[normalize-space()='Unique ID']/.."

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url

    def wait_until_loaded(self) -> "StudentProfilePage":
        self.wait_until(lambda: self.exists(self.UNIQUE_ID), "Student profile did not load")
        return self

    def eps_id(self) -> str:
        m = re.search(r"EPS\d+", self.text_of(self.UNIQUE_ID))
        return m.group(0) if m else ""

    def back_to_students(self) -> StudentsPage:
        self.visible(self.BREADCRUMB).evaluate("el => el.click()")
        self.wait_until(lambda: urlparse(self.page.url).path.rstrip("/") == StudentsPage.PATH)
        return StudentsPage(self.page, self.base_url, self.timeout).wait_until_loaded()
