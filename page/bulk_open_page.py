"""Page object for Enrolments > Bulk Open (/enrolments/bulk-open).

v3 (Nov 2026): "Enrol everyone in some batches into another batch." Form:
* From batches (#from-batches): multi-select picker with search; once picked
  it shows "N batch(es) selected".
* To batch (#to-batch): single picker with search.
* Mentor required (#mentor-required) and Make call (#make-call, "Needs a
  mentor": disabled and cleared until Mentor required is ticked).
* Submit. With nothing chosen it shows "Choose at least one batch to open
  from." and "Choose the batch to open."
History table CREATED, FROM BATCHES, TO BATCH, MENTOR REQUIRED, MAKE CALL,
FIRST CALL, STATUS, COUNT, CREATED BY, 25 per page, newest first.

Old dashboard (/staff-dashboard/batch_bulk_open/): select2 multi-select
"From Batches", "To Batch" select, Mentor Required and Make Call checkboxes
(independent), Submit; the last 20 bulk opens below.

A real bulk open enrols many students, so this page object never submits a
filled form: submit_empty() refuses unless nothing is chosen.
"""

from __future__ import annotations

import re
from datetime import datetime

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_HISTORY_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.children.length >= 9)
  .map(tr => {
    const c = [...tr.children].map(td => td.innerText.trim());
    return {created: c[0], from_batches: c[1].split(',').map(s => s.trim()).filter(Boolean), to_batch: c[2],
            mentor_required: c[3], make_call: c[4], first_call: c[5], status: c[6], count: c[7], created_by: c[8],
            height: Math.round(tr.getBoundingClientRect().height)};
  })
"""

_SET_SEARCH_JS = """
(value) => {
  const inp = document.querySelector('[data-radix-popper-content-wrapper] input');
  if (!inp) return false;
  inp.focus();
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(inp, value);
  inp.dispatchEvent(new Event('input', {bubbles: true}));
  return true;
}
"""


class BulkOpenPage(BasePage):
    PATH = "/enrolments/bulk-open"

    HEADING = "xpath=//main//h1[normalize-space()='Bulk Open']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Bulk Open']/following-sibling::p[1]"
    FROM = "#from-batches"
    TO = "#to-batch"
    MENTOR = "#mentor-required"
    CALL = "#make-call"
    SUBMIT = "xpath=//main//form//button[normalize-space()='Submit'] | //main//button[@type='submit'][normalize-space()='Submit']"
    POPUP = "[data-radix-popper-content-wrapper]"
    OPTION = "[data-radix-popper-content-wrapper] [role='option']"
    FIELD_ERROR = "main [data-slot='field-error']"
    HISTORY_HEADERS = "main table thead th"
    HISTORY_ROWS = "main table tbody tr"
    LOADING = "main [data-slot='list-loading']"
    NEXT_PAGE = "main button[aria-label='Next page']"
    PREVIOUS_PAGE = "main button[aria-label='Previous page']"
    TOAST = "[data-sonner-toast]"

    EXPECTED_COLUMNS = ["CREATED", "FROM BATCHES", "TO BATCH", "MENTOR REQUIRED", "MAKE CALL",
                        "FIRST CALL", "STATUS", "COUNT", "CREATED BY"]
    EMPTY_ERRORS = ["Choose at least one batch to open from.", "Choose the batch to open."]
    FROM_PLACEHOLDER = "Search & select batches"
    TO_PLACEHOLDER = "Search & select batch"
    PAGE_SIZE = 25

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self) -> str:
        return f"{self.base_url}{self.PATH}"

    def open(self) -> "BulkOpenPage":
        self.open_url(self.url())
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "BulkOpenPage":
        self.wait_until(lambda: self.exists(f"{self.HISTORY_ROWS} td:nth-child(9)") and not self.exists(self.LOADING),
                        "Bulk Open history did not load")
        return self

    # ------------------------------------------------------------------ form
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def from_label(self) -> str:
        return self.text_of(self.FROM)

    def to_label(self) -> str:
        return self.text_of(self.TO)

    def mentor_required(self) -> bool:
        return self.loc(self.MENTOR).first.is_checked()

    def make_call(self) -> bool:
        return self.loc(self.CALL).first.is_checked()

    def make_call_enabled(self) -> bool:
        return self.loc(self.CALL).first.is_enabled()

    def toggle(self, which: str) -> None:
        """Click the label of 'mentor' or 'call'."""
        field_id = {"mentor": "mentor-required", "call": "make-call"}[which]
        self.loc(f"label[for='{field_id}']").first.click()

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    def invalid_fields(self) -> list[str]:
        return [el for el in ("from-batches", "to-batch")
                if self.loc(f"#{el}").first.get_attribute("aria-invalid") == "true"]

    # -------------------------------------------------------------- pickers
    def open_picker(self, which: str) -> None:
        self.visible(self.FROM if which == "from" else self.TO).click()
        self.wait_until(lambda: self.any_visible(f"{self.POPUP} input"), f"The {which} picker did not open")

    def search_picker(self, text: str) -> list[str]:
        self.js(_SET_SEARCH_JS, text)
        self.page.wait_for_timeout(500)
        return self.picker_options()

    def picker_options(self) -> list[str]:
        return [t.strip() for t in self.loc(self.OPTION).all_inner_texts()]

    def option_enabled(self, text: str) -> bool:
        option = self.loc(self.OPTION).filter(has_text=re.compile(rf"^\s*{re.escape(text)}\s*$")).first
        return option.get_attribute("aria-disabled") != "true" and option.get_attribute("data-disabled") is None

    def pick(self, which: str, text: str) -> None:
        """Choose a batch in a picker. Never submits."""
        self.open_picker(which)
        self.search_picker(text)
        self.loc(self.OPTION).filter(has_text=re.compile(rf"^\s*{re.escape(text)}\s*$")).first.click()
        # A single picker closes itself; give it time so a stray Escape can't
        # close the next picker. A multi picker stays open: close it.
        if self.try_wait(lambda: not self.any_visible(self.POPUP), 2) is None:
            self.press_escape()
            self.wait_until(lambda: not self.any_visible(self.POPUP), "Picker did not close")

    def close_picker(self) -> None:
        if self.any_visible(self.POPUP):
            self.press_escape()

    # --------------------------------------------------------------- submit
    def submit_empty(self) -> list[str]:
        """Press Submit with nothing chosen (so nothing can be opened); return the errors."""
        if self.from_label() != self.FROM_PLACEHOLDER or self.to_label() != self.TO_PLACEHOLDER:
            raise AssertionError("Refusing to press Submit with batches chosen: it would really bulk-open students")
        self.click(self.SUBMIT)
        self.wait_until(self.errors, "Submit showed no errors")
        return self.errors()

    def submit_enabled(self) -> bool:
        return self.loc(self.SUBMIT).first.is_enabled()

    # -------------------------------------------------------------- history
    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HISTORY_HEADERS).all_inner_texts()]

    def history(self) -> list[dict]:
        return self.js(_READ_HISTORY_JS)

    def next_page(self) -> "BulkOpenPage":
        before = [r["created"] for r in self.history()]
        self.loc(self.NEXT_PAGE).first.click()
        self.wait_until(lambda: [r["created"] for r in self.history()] != before, "Next page did not change the history")
        return self.wait_until_loaded()


def parse_created(text: str) -> datetime:
    """'11 Nov 2026, 10:10 AM' -> datetime."""
    return datetime.strptime(text.strip(), "%d %b %Y, %I:%M %p")
