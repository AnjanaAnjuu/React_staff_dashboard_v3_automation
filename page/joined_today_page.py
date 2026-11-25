"""Page objects for Enrolments > Joined Today and an enrolment's Payments page.

Joined Today (/enrolments/joined-today), Nov 2026:
* h1 "Joined Today", "Premium enrolments activated on a day, today unless
  you pick another.", an "Export CSV" button.
* Search box "Name or phone" (URL ?q=), a date picker "Activated today" /
  "Activated yesterday" / "Activated 1 Dec 2026" (URL ?date=YYYY-MM-DD, future
  days disabled in the picker).
* Table ACTIVATION DATE, CREATED DATE, NAME, PHONE, BATCH, FEE (Fee /
  Discount / Received), MENTOR, ACTIONS (a "Details of <name>" link). Every
  column except ACTIVATION DATE and ACTIONS sorts; URL ?sort=fee&dir=desc.
* Live text "Showing 1–3 of 3" or "No enrolments"; empty table text such as
  "No enrolments were activated on 1 Dec 2026." or
  "No enrolments match “x” on 24 Nov 2026.".
* The list request (/api/v3/enrolments/joined) is slow on the dev server
  (7–47 s seen) and the page gives up after 15 s and retries, so waits here
  are long (LOAD_TIMEOUT).

EnrolmentPaymentsPage (/enrolments/<id>/payments) is only what the
end-to-end test needs: the summary and Add Payment (offline).

Read-only, except EnrolmentPaymentsPage.add_offline_payment().
"""

from __future__ import annotations

import re
import time
from datetime import date, datetime
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.querySelector('a[href^="/students/"]'))
  .map(tr => {
    const c = [...tr.children].map(td => td.innerText.trim());
    const money = (label) => {
      const m = (c[5] || '').match(new RegExp(label + '\\\\s*(-?₹[\\\\d,]+)'));
      return m ? m[1] : '';
    };
    const link = tr.querySelector('a[href^="/students/"]');
    return {activation: c[0], created: c[1], name: c[2], phone: c[3], batch: c[4],
            fee: money('Fee'), discount: money('Discount'), received: money('Received'),
            mentor: c[6], student_id: link.getAttribute('href').split('/').pop(),
            details_label: link.getAttribute('aria-label') || ''};
  })
"""


def rupees(text: str) -> int:
    digits = re.sub(r"[^\d-]", "", text or "")
    return int(digits) if digits not in ("", "-") else 0


def day_label(day: date) -> str:
    """The calendar button's aria-label, e.g. 'Tuesday, November 24th, 2026'."""
    n = day.day
    suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{day:%A}, {day:%B} {n}{suffix}, {day.year}"


class JoinedTodayPage(BasePage):
    PATH = "/enrolments/joined-today"
    API_PATH = "/api/v3/enrolments/joined"

    HEADING = "xpath=//main//h1"
    DESCRIPTION = "xpath=//main//h1/following-sibling::p[1]"
    SEARCH = "main input[type='search']"
    # The page is up when its own search box shows (the login page has an h1 too).
    READY = SEARCH
    DATE_BUTTON = "main button[data-slot='popover-trigger']"
    CALENDAR = "[data-radix-popper-content-wrapper]"
    EXPORT = "xpath=//main//button[normalize-space()='Export CSV']"
    LIVE = "main [aria-live]"
    HEADERS = "main table thead th"
    DETAILS_LINKS = "main table tbody a[href^='/students/']"
    EMPTY_CELL = "main table tbody td[colspan]"
    LOAD_ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"
    LOADING = "main [data-slot='list-loading']"
    TOAST = "[data-sonner-toast]"
    NEXT_PAGE = "main button[aria-label='Next page']"

    EXPECTED_COLUMNS = ["ACTIVATION DATE", "CREATED DATE", "NAME", "PHONE", "BATCH", "FEE", "MENTOR", "ACTIONS"]
    SORTABLE = ["CREATED DATE", "NAME", "PHONE", "BATCH", "FEE", "MENTOR"]
    CSV_COLUMNS = ["Activation Date", "Created Date", "Name", "Phone", "Batch", "Fee", "Discount",
                   "Fee Received", "Mentor"]
    LOAD_TIMEOUT = 60  # seconds; the list request is slow on the dev server
    CLIENT_LIMIT = 15  # seconds the page waits for the list request before retrying

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "JoinedTodayPage":
        self.open_url(self.url(**params))
        return self

    def is_loading(self) -> bool:
        if self.exists(self.LOADING):
            return True
        cell = self.loc(self.EMPTY_CELL)
        return bool(cell.count()) and "Loading" in cell.first.inner_text()

    def has_loaded(self) -> bool:
        if self.exists(self.LOAD_ERROR):
            return True
        if self.is_loading():
            return False
        return self.exists(self.DETAILS_LINKS) or self.exists(self.EMPTY_CELL)

    def wait_until_loaded(self, timeout: float | None = None) -> "JoinedTodayPage":
        self.wait_until(self.has_loaded, "Joined Today did not finish loading",
                        timeout=timeout or self.LOAD_TIMEOUT)
        return self

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    def time_list_request(self) -> float:
        """Reload the page and return how many seconds the list request took."""
        with self.page.expect_response(lambda r: self.API_PATH in r.url,
                                       timeout=self.LOAD_TIMEOUT * 1000) as info:
            started = time.monotonic()
            self.page.reload()
        info.value.finished()
        return time.monotonic() - started

    # --------------------------------------------------------------- reading
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def date_label(self) -> str:
        return self.text_of(self.DATE_BUTTON)

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def sortable_columns(self) -> list[str]:
        headers = self.loc(self.HEADERS)
        return [headers.nth(i).inner_text().strip().upper() for i in range(headers.count())
                if headers.nth(i).locator("button").count()]

    def sort_state(self) -> dict[str, str]:
        headers = self.loc(self.HEADERS)
        state = {}
        for i in range(headers.count()):
            sort = headers.nth(i).get_attribute("aria-sort")
            if sort in ("ascending", "descending"):
                state[headers.nth(i).inner_text().strip().upper()] = sort
        return state

    def rows(self) -> list[dict]:
        """[{'activation', 'created', 'name', 'phone', 'batch', 'fee', 'discount',
        'received', 'mentor', 'student_id', 'details_label'}] for the shown page."""
        return self.js(_READ_ROWS_JS)

    def all_rows(self) -> list[dict]:
        rows = self.rows()
        while self.exists(self.NEXT_PAGE) and self.loc(self.NEXT_PAGE).first.is_enabled():
            self._after(lambda: self.loc(self.NEXT_PAGE).first.click())
            rows += self.rows()
        return rows

    def rows_for(self, student_id: str) -> list[dict]:
        return [r for r in self.rows() if r["student_id"] == str(student_id)]

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def total(self) -> int:
        m = re.search(r"of ([\d,]+)", self.live_text())
        return int(m.group(1).replace(",", "")) if m else 0

    def is_empty(self) -> bool:
        return not self.exists(self.DETAILS_LINKS) and self.exists(self.EMPTY_CELL) and not self.is_loading()

    def empty_message(self) -> str:
        cell = self.loc(self.EMPTY_CELL)
        return cell.first.inner_text().strip() if cell.count() else ""

    def empty_text(self) -> str:  # kept for older callers
        return self.empty_message()

    # --------------------------------------------------------------- actions
    def _signature(self) -> str:
        return "|".join(f"{r['student_id']}:{r['batch']}" for r in self.rows())

    def _after(self, action) -> "JoinedTodayPage":
        """Run an action that reloads the list, then wait for the new rows.

        The URL changes at once but the slow list redraws later, so wait for
        the rows (or the loading state) to change, not just the URL.
        """
        before = (self.current_url(), self.live_text(), self._signature())
        action()
        self.try_wait(lambda: self.is_loading()
                      or (self.current_url(), self.live_text(), self._signature()) != before, self.timeout)
        self.wait_until_loaded()
        # A sort can keep the same rows and count: give the redraw a moment.
        self.try_wait(lambda: self._signature() != before[2], 5)
        return self.wait_until_loaded()

    def search(self, text: str) -> "JoinedTodayPage":
        box = self.visible(self.SEARCH)

        def type_it():
            box.fill("")
            if text:
                box.press_sequentially(text)

        self._after(type_it)
        self.wait_until(lambda: self.query_params().get("q", "").strip() == text.strip(),
                        f"Search {text!r} never reached the URL", timeout=self.LOAD_TIMEOUT)
        return self.wait_until_loaded()

    def sort_by(self, column: str) -> "JoinedTodayPage":
        headers = self.loc(self.HEADERS)
        index = next(i for i in range(headers.count()) if headers.nth(i).inner_text().strip().upper() == column.upper())
        return self._after(lambda: headers.nth(index).locator("button").first.click())

    def open_calendar(self) -> None:
        self.visible(self.DATE_BUTTON).click()
        self.wait_until(lambda: self.any_visible(f"{self.CALENDAR} button[aria-label*=', 20']"),
                        "Date picker did not open")

    def day_enabled(self, day: date) -> bool | None:
        """In the open calendar: is that day clickable? None if not on screen."""
        button = self.loc(f"{self.CALENDAR} button[aria-label*={day_label(day)!r}]")
        if not button.count():
            return None
        b = button.first
        return b.is_enabled() and b.get_attribute("aria-disabled") != "true"

    def pick_day(self, day: date) -> "JoinedTodayPage":
        """Open the date picker and click a day of the month on screen."""
        self.open_calendar()
        button = self.loc(f"{self.CALENDAR} button[aria-label*={day_label(day)!r}]").first
        return self._after(button.click)

    def export_csv(self, folder: str) -> dict:
        """Click Export CSV and read the downloaded file.

        Returns {'filename', 'bom', 'header', 'rows' (list of lists), 'toasts'}.
        """
        import csv
        import io
        import os

        with self.page.expect_download(timeout=self.LOAD_TIMEOUT * 1000) as info:
            self.visible(self.EXPORT).click()
        download = info.value
        path = os.path.join(folder, download.suggested_filename)
        download.save_as(path)
        raw = open(path, "rb").read()
        text = raw.decode("utf-8-sig")
        table = list(csv.reader(io.StringIO(text)))
        self.try_wait(lambda: self.texts(self.TOAST, visible_only=False), 5)
        return {"filename": download.suggested_filename, "bom": raw.startswith(b"\xef\xbb\xbf"),
                "header": table[0] if table else [], "rows": table[1:],
                "toasts": self.texts(self.TOAST, visible_only=False)}


def parse_day(text: str) -> date:
    """'25 Nov 2026' -> date."""
    return datetime.strptime(text.strip(), "%d %b %Y").date()


def parse_created(text: str) -> datetime:
    """'25 Nov 2026, 1:28 PM' -> datetime."""
    return datetime.strptime(text.strip(), "%d %b %Y, %I:%M %p")


class EnrolmentPaymentsPage(BasePage):
    """Only what the Joined Today end-to-end test needs from /enrolments/<id>/payments."""

    ADD_PAYMENT = "xpath=//main//button[normalize-space()='Add Payment']"
    DIALOG = "[role='dialog']"
    PAYMENT_TYPE = "[role='dialog'] #add-payment-type"
    AMOUNT = "[role='dialog'] #add-payment-amount"
    SCREENSHOT = "[role='dialog'] #add-payment-image"
    PREVIEW = "xpath=//*[@role='dialog']//button[normalize-space()='Preview']"
    SUBMIT = "xpath=//*[@role='dialog']//button[normalize-space()='Submit Payment']"
    TOAST = "[data-sonner-toast]"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    def open(self, enrolment_id: int | str) -> "EnrolmentPaymentsPage":
        self.open_url(f"{self.base_url}/enrolments/{enrolment_id}/payments")
        self.visible(self.ADD_PAYMENT)
        return self

    def summary(self) -> dict[str, str]:
        """{'Enrolment': 'Active', 'Amount Collected': '₹7,999', 'Pending Amount': '₹0', ...}"""
        text = self.text_of("main")
        out = {}
        for label in ("Enrolment", "Amount Collected", "Pending Amount", "Enrolment Expiry"):
            m = re.search(rf"\n{re.escape(label)}\n([^\n]+)", text)
            if m:
                out[label] = m.group(1).strip()
        return out

    def add_offline_payment(self, screenshot_path: str) -> str:
        """CHANGES DATA. Record the suggested amount as an offline payment; return the toast."""
        self.click(self.ADD_PAYMENT)
        self.visible(self.AMOUNT)
        self.loc(self.PAYMENT_TYPE).first.evaluate(
            """ctl => { let sel = ctl.parentElement.querySelector('select');
                       if (!sel) { let n = ctl.nextElementSibling; while (n && n.tagName !== 'SELECT') n = n.nextElementSibling; sel = n; }
                       const o = [...sel.options].find(o => o.text.trim() === 'Offline');
                       Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(sel, o.value);
                       sel.dispatchEvent(new Event('change', {bubbles: true})); }"""
        )
        self.loc(self.SCREENSHOT).first.wait_for(state="attached")
        self.loc(self.SCREENSHOT).first.set_input_files(screenshot_path)
        self.click(self.PREVIEW)
        self.click(self.SUBMIT)
        self.wait_until(lambda: self.texts(self.TOAST, visible_only=False), "No message after Submit Payment")
        return self.texts(self.TOAST, visible_only=False)[0]
