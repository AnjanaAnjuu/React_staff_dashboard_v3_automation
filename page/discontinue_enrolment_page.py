"""Page objects for discontinuing an enrolment.

* DiscontinueEnrolmentPage: the dialog opened by "Discontinue An Enrolment" in
  the Danger zone of /students/<id>. Fields: Batch, Reason, Amount Received
  (read-only), "Discontinue with refund", Remark. Buttons: Submit, Close (X).
* DiscontinuedListPage: Enrolments > Discontinued at /enrolments/discontinued.

Only ``submit()`` discontinues anything. Every other method only reads, picks
values or closes the dialog.
"""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urlencode

from playwright.sync_api import Page

from page.base_page import BasePage

_SELECT_OPTIONS_JS = "s => [...s.options].filter(o => o.value).map(o => o.textContent.trim())"


class DiscontinueEnrolmentPage(BasePage):
    OPEN_BUTTON = "xpath=//main//button[normalize-space()='Discontinue An Enrolment']"
    DIALOG = "[role='dialog']"
    TITLE = "[role='dialog'] h2, [role='dialog'] [data-slot='dialog-title']"
    BATCH = "#discontinue-enrolment"
    REASON = "#discontinue-reason"
    AMOUNT = "#discontinue-amount-received"
    REFUND = "#discontinue-refund"
    REMARK = "#discontinue-remark"
    SUBMIT = "[role='dialog'] button[type='submit']"
    CLOSE = "xpath=//*[@role='dialog']//button[@aria-label='Close' or normalize-space()='Close']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    OPTION = "[role='option']"
    TOAST = "[data-sonner-toast]"
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error'], [role='dialog'] [role='alert']"

    REASON_PLACEHOLDER = "Select a reason"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    def _el(self, selector: str):
        return self.loc(selector).first

    # ------------------------------------------------------------ open/close
    def open_dialog(self) -> "DiscontinueEnrolmentPage":
        button = self.visible(self.OPEN_BUTTON)
        self.scroll_center(button)
        button.click()
        self.wait_until(lambda: self.exists(self.REASON), "Discontinue dialog did not open")
        return self

    def is_open(self) -> bool:
        return self.exists(self.REASON)

    def close_with_x(self) -> None:
        self.visible_items(self.CLOSE)[-1].click()
        self.wait_until(lambda: not self.is_open())

    def close_with_escape(self) -> None:
        self.press_escape()
        self.wait_until(lambda: not self.is_open())

    def has_cancel_button(self) -> bool:
        return self.exists(self.CANCEL)

    # --------------------------------------------------------------- reading
    def title(self) -> str:
        found = self.texts(self.TITLE, visible_only=False)
        return found[0] if found else self._el(self.DIALOG).inner_text().split("\n")[0].strip()

    def labels(self) -> list[str]:
        return [t.strip() for t in self._el(self.DIALOG).locator("label").all_inner_texts() if t.strip()]

    def _select_after(self, control_selector: str):
        """The hidden native <select> that mirrors a combobox."""
        return self._el(control_selector).locator("xpath=following::select[1]")

    def batch_options(self) -> list[str]:
        return self._select_after(self.BATCH).evaluate(_SELECT_OPTIONS_JS)

    def batch_label(self) -> str:
        return self._el(self.BATCH).inner_text().strip()

    def reason_options(self) -> list[str]:
        return self._select_after(self.REASON).evaluate(_SELECT_OPTIONS_JS)

    def reason_label(self) -> str:
        return self._el(self.REASON).inner_text().strip()

    def amount_received(self) -> str:
        return self._el(self.AMOUNT).input_value()

    def amount_is_read_only(self) -> bool:
        el = self._el(self.AMOUNT)
        return el.get_attribute("readonly") is not None or not el.is_enabled()

    def refund_enabled(self) -> bool:
        return self._el(self.REFUND).is_enabled()

    def submit_enabled(self) -> bool:
        return self._el(self.SUBMIT).is_enabled()

    def is_required(self, selector: str) -> bool:
        el = self._el(selector)
        return el.get_attribute("aria-required") == "true" or el.get_attribute("required") is not None

    def dialog_text(self) -> str:
        return self._el(self.DIALOG).inner_text()

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    # ------------------------------------------------------------- choosing
    def _choose(self, control_selector: str, text: str) -> None:
        self._el(control_selector).click()
        options = self.loc(self.OPTION)
        option = self.wait_until(
            lambda: next((options.nth(i) for i in range(options.count())
                          if options.nth(i).inner_text().strip() == text), False),
            f"No option {text!r}",
        )
        option.scroll_into_view_if_needed()
        option.click()
        self.wait_until(lambda: self._el(control_selector).inner_text().strip() == text)

    def choose_batch(self, name: str) -> None:
        self._choose(self.BATCH, name)

    def choose_reason(self, reason: str) -> None:
        self._choose(self.REASON, reason)

    def type_remark(self, text: str) -> None:
        field = self._el(self.REMARK)
        field.click()
        field.fill("")
        field.press_sequentially(text)

    # ---------------------------------------------------------------- submit
    def submit(self, batch: str, reason: str, remark: str, refund: bool = False) -> dict:
        """DISCONTINUES AN ENROLMENT. Fill the dialog, press Submit, report what happened."""
        self.choose_batch(batch)
        self.choose_reason(reason)
        if refund != self._el(self.REFUND).is_checked():
            self._el(self.REFUND).click()
        self.type_remark(remark)
        self._el(self.SUBMIT).click()
        self.wait_until(lambda: not self.is_open() or self.errors(), "Submit neither closed nor showed an error")
        return {
            "closed": not self.is_open(),
            "errors": self.errors() if self.is_open() else [],
            "toasts": self.texts(self.TOAST, visible_only=False),
        }


_READ_DISCONTINUED_JS = """
() => {
  const headers = [...document.querySelectorAll('main table thead th')].map(th => th.textContent.trim().toUpperCase());
  return [...document.querySelectorAll('main table tbody tr')]
    .filter(tr => tr.querySelector('a[href^="/students/"]'))
    .map(tr => {
      const row = {};
      [...tr.children].forEach((td, i) => { row[headers[i] || i] = td.textContent.trim(); });
      row.__href = tr.querySelector('a[href^="/students/"]').getAttribute('href');
      return row;
    });
}
"""


class DiscontinuedListPage(BasePage):
    PATH = "/enrolments/discontinued"
    HEADING = "xpath=//main//h1[normalize-space()='Discontinued']"
    SEARCH = "main input[type='search']"
    LIVE = "main [aria-live]"
    LINKS = "main table tbody a[href^='/students/']"
    EMPTY = "xpath=//main//tbody//*[starts-with(normalize-space(),'No ')]"
    LOADING = "main [data-slot='list-loading']"
    EXPECTED_COLUMNS = ["JOINED", "NAME", "PHONE", "BATCH", "FEE", "PAID", "LEAD SCORE", "ACTIONS"]

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    def url(self, **params) -> str:
        query = urlencode(params)
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "DiscontinuedListPage":
        self.open_url(self.url(**params))
        return self

    def wait_until_loaded(self) -> "DiscontinuedListPage":
        self.wait_until(
            lambda: (self.exists(self.LINKS) or self.exists(self.EMPTY))
            and not self.exists(self.LOADING)
            and "Updating results" not in self.live_text(),
            "Discontinued list did not load",
        )
        return self

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def total(self) -> int:
        m = re.search(r"of ([\d,]+)", self.live_text())
        return int(m.group(1).replace(",", "")) if m else 0

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc("main table thead th").all_inner_texts()]

    def rows(self) -> list[dict]:
        return self.js(_READ_DISCONTINUED_JS)

    def rows_for(self, student_id: str) -> list[dict]:
        return [r for r in self.rows() if r["__href"].rstrip("/").endswith(f"/{student_id}")]

    def search(self, text: str) -> "DiscontinuedListPage":
        box = self.visible(self.SEARCH)
        box.click()
        box.fill("")
        box.press_sequentially(text)
        self.wait_until(lambda: text.strip() in self.live_text() or self.exists(self.EMPTY))
        return self.wait_until_loaded()

    @staticmethod
    def joined_at(row: dict) -> datetime:
        return datetime.strptime(row["JOINED"], "%d %b %Y, %I:%M %p")
