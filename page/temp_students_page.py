"""Page objects for Students > Temp Students (/students/temp).

v3 (Nov 2026):
* List: "Temp Students" / "Phone numbers that started signing up but never
  created an account, newest first." Search #temp-student-search ("Phone
  number", URL ?q=). Table ID (sortable, ?sort=id), CREATED (sortable, the
  default, newest first; ?dir=asc), PHONE, DETAILS; 50 per page; First /
  Previous / Next / Last page buttons; "Showing 1–50 of 5,55,341". A whole
  row opens /students/temp/<id>.
* Details (/students/temp/<id>, tab "Incomplete sign-up"): the phone as
  heading, "Started signing up on <date> but never created an account.",
  Details (ID, Phone, Created) and an "OTPs sent" table (ID, SENT, CODE).

Old dashboard (/staff-dashboard/temp/student/manager/): DataTable #, Created,
Phone, Actions (Details -> /staff-dashboard/temp/user/<id>/ with Name, Phone
and an OTPs table); 10/25/50/100 per page, every column sortable, and the
search matches the ID too.

Read-only: nothing on these pages changes data.
"""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.querySelector('a[href^="/students/temp/"]'))
  .map(tr => {
    const c = [...tr.children].map(td => td.innerText.trim());
    return {id: c[0], created: c[1], phone: c[2],
            href: tr.querySelector('a[href^="/students/temp/"]').getAttribute('href')};
  })
"""


def parse_created(text: str) -> datetime:
    """'26 Nov 2026, 2:05 PM' -> datetime."""
    return datetime.strptime(text.strip(), "%d %b %Y, %I:%M %p")


def digits(text: str) -> str:
    return re.sub(r"\D", "", text or "")


def shown_phone(number: str) -> str:
    """'919876543210' -> '+91 98765 43210', the way v3 shows Indian numbers."""
    d = digits(number)
    if len(d) == 10:
        d = "91" + d
    return f"+91 {d[2:7]} {d[7:]}" if d.startswith("91") and len(d) == 12 else f"+{d}"


class TempStudentsPage(BasePage):
    PATH = "/students/temp"

    HEADING = "xpath=//main//h1[normalize-space()='Temp Students']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Temp Students']/following-sibling::p[1]"
    SEARCH = "#temp-student-search"
    HEADERS = "main table thead th"
    LINKS = "main table tbody a[href^='/students/temp/']"
    EMPTY = "main table tbody td[colspan]"
    LIVE = "main [aria-live]"
    LOADING = "main [data-slot='list-loading']"
    FIRST_PAGE = "main button[aria-label='First page']"
    PREVIOUS_PAGE = "main button[aria-label='Previous page']"
    NEXT_PAGE = "main button[aria-label='Next page']"
    LAST_PAGE = "main button[aria-label='Last page']"

    DESCRIPTION_TEXT = "Phone numbers that started signing up but never created an account, newest first."
    EXPECTED_COLUMNS = ["ID", "CREATED", "PHONE", "DETAILS"]
    SORTABLE = ["ID", "CREATED"]
    PAGE_SIZE = 50
    LOAD_TIMEOUT = 60

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "TempStudentsPage":
        self.open_url(self.url(**params))
        return self.wait_until_loaded()

    def is_loading(self) -> bool:
        cell = self.loc(self.EMPTY)
        return (self.exists(self.LOADING) or "Updating results" in self.live_text()
                or (bool(cell.count()) and "Loading" in cell.first.inner_text()))

    def wait_until_loaded(self) -> "TempStudentsPage":
        self.wait_until(lambda: (self.exists(self.LINKS) or self.exists(self.EMPTY)) and not self.is_loading(),
                        "Temp Students list did not load", timeout=self.LOAD_TIMEOUT)
        return self

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    # --------------------------------------------------------------- reading
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def showing(self) -> tuple[int, int, int] | None:
        """'Showing 51–100 of 5,55,341' -> (51, 100, 555341). Numbers may be negative."""
        m = re.search(r"Showing (-?[\d,]+)\D+?(-?[\d,]+) of ([\d,]+)", self.live_text())
        return tuple(int(g.replace(",", "")) for g in m.groups()) if m else None

    def total(self) -> int:
        s = self.showing()
        return s[2] if s else 0

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def sortable_columns(self) -> list[str]:
        headers = self.loc(self.HEADERS)
        return [headers.nth(i).inner_text().strip().upper() for i in range(headers.count())
                if headers.nth(i).locator("button").count()]

    def sort_state(self) -> dict[str, str]:
        headers = self.loc(self.HEADERS)
        out = {}
        for i in range(headers.count()):
            sort = headers.nth(i).get_attribute("aria-sort")
            if sort in ("ascending", "descending"):
                out[headers.nth(i).inner_text().strip().upper()] = sort
        return out

    def rows(self) -> list[dict]:
        """[{'id', 'created', 'phone', 'href'}]"""
        return [] if self.is_empty() else self.js(_READ_ROWS_JS)

    def ids(self) -> list[int]:
        return [int(r["id"]) for r in self.rows()]

    def is_empty(self) -> bool:
        return not self.exists(self.LINKS) and self.exists(self.EMPTY)

    def empty_message(self) -> str:
        cell = self.loc(self.EMPTY)
        return cell.first.inner_text().strip() if cell.count() else ""

    def button_enabled(self, selector: str) -> bool:
        return self.loc(selector).first.is_enabled()

    # --------------------------------------------------------------- actions
    def _signature(self) -> str:
        return "|".join(r["id"] for r in self.rows())

    def _after(self, action) -> "TempStudentsPage":
        before = (self.current_url(), self.live_text(), self._signature())
        action()
        self.try_wait(lambda: self.is_loading()
                      or (self.current_url(), self.live_text(), self._signature()) != before, self.timeout)
        return self.wait_until_loaded()

    def search(self, text: str) -> "TempStudentsPage":
        box = self.visible(self.SEARCH)

        def type_it():
            box.click()
            box.fill("")
            if text:
                box.press_sequentially(text)

        self._after(type_it)
        self.wait_until(lambda: self.query_params().get("q", "").strip() == text.strip(),
                        f"Search {text!r} never reached the URL", timeout=self.LOAD_TIMEOUT)
        # The URL changes before the new rows arrive.
        self.try_wait(lambda: text.strip() in self.live_text() or self.is_empty(), self.LOAD_TIMEOUT)
        return self.wait_until_loaded()

    def sort_by(self, column: str) -> "TempStudentsPage":
        headers = self.loc(self.HEADERS)
        index = next(i for i in range(headers.count()) if headers.nth(i).inner_text().strip().upper() == column.upper())
        return self._after(lambda: headers.nth(index).locator("button").first.click())

    def go(self, selector: str) -> "TempStudentsPage":
        return self._after(lambda: self.loc(selector).first.click())

    def open_row(self, index: int = 0) -> "TempStudentDetailsPage":
        """Click the row itself (not the Details link)."""
        self.loc("main table tbody tr").nth(index).locator("td").first.click()
        details = TempStudentDetailsPage(self.page, self.base_url, self.timeout)
        return details.wait_until_loaded()

    def open_details(self, index: int = 0) -> "TempStudentDetailsPage":
        self.loc(self.LINKS).nth(index).click()
        details = TempStudentDetailsPage(self.page, self.base_url, self.timeout)
        return details.wait_until_loaded()


class TempStudentDetailsPage(BasePage):
    """/students/temp/<id>: one incomplete sign-up and the OTPs sent to it."""

    HEADING = "main h1"
    DETAILS = "main dl"
    OTP_ROWS = "main table tbody tr"
    ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"
    BACK = "main a[href='/students/temp']"
    # Not "main h1": the login page has an h1 too.
    READY = "xpath=//main//*[normalize-space()='OTPs sent' or normalize-space()=\"This page couldn't load\"]"

    TITLE = "Incomplete sign-up"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    def url(self, temp_id) -> str:
        return f"{self.base_url}/students/temp/{temp_id}"

    def open(self, temp_id) -> "TempStudentDetailsPage":
        self.open_url(self.url(temp_id))
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "TempStudentDetailsPage":
        self.wait_until(lambda: self.exists(self.ERROR) or "Not found" in self.text_of("main")
                        or ("OTPs sent" in self.text_of("main") and "Loading" not in self.text_of("main")),
                        "Temp student details did not load", timeout=TempStudentsPage.LOAD_TIMEOUT)
        return self

    def has_error(self) -> bool:
        return self.exists(self.ERROR)

    def main_text(self) -> str:
        return self.text_of("main")

    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def field(self, label: str) -> str:
        """Value next to 'ID', 'Phone' or 'Created' in the Details block."""
        lines = [line.strip() for line in self.main_text().split("\n") if line.strip()]
        start = lines.index("Details") if "Details" in lines else 0
        for i in range(start, len(lines) - 1):
            if lines[i] == label:
                return lines[i + 1]
        return ""

    def otps(self) -> list[dict]:
        return self.js("""() => [...document.querySelectorAll('main table tbody tr')]
          .map(tr => [...tr.children].map(td => td.innerText.trim()))
          .filter(c => c.length >= 3).map(c => ({id: c[0], sent: c[1], code: c[2]}))""")
