"""Page object for Mentors > Bulk Update (/mentors/bulk-update).

v3 (Nov 2026): "Pick students' premium enrolments and give them all a new
mentor."
* Search #bulk-update-search ("Name, phone or batch", URL ?q=), mentor filter
  #bulk-update-mentor ("All mentors"), batch filter #bulk-update-batch ("All
  batches", the chosen mentor's batches), "Recently assigned only".
* Table: checkbox ("Select <name>"), NAME, PHONE, BATCH, STATUS, MENTOR, 100
  per page; "Select every student on this page" in the header.
* "Selected students (N)" panel with Clear, listing "<name> · <phone>";
  "Update mentor" (disabled until something is ticked) opens "Update Mentor":
  "Choose the mentor for the N enrolments selected.", New mentor picker,
  Cancel / Update.
* The list request is slow on the dev server (3-7 s), so waits are long.

Old dashboard (/staff-dashboard/mentor_bulk_update/): Mentors and Batch
selects, "Recently Assigned Students Only", a student DataTable (Name, Phone,
Batch, Status, Actions), Select / Bulk Update, a "Mentor Update" modal.

Changing mentors moves students between people, so this page object never
presses Update; it only ticks rows and opens/cancels the dialog.
"""

from __future__ import annotations

import re

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.querySelector('input[type=checkbox]'))
  .map(tr => {
    const c = [...tr.children].map(td => td.innerText.trim());
    const box = tr.querySelector('input[type=checkbox]');
    return {checkbox_label: box.getAttribute('aria-label') || '', checked: box.checked,
            name: c[1], phone: c[2], batch: c[3], status: c[4], mentor: c[5]};
  })
"""

_SET_POPUP_SEARCH_JS = """
(value) => {
  const inputs = [...document.querySelectorAll('[data-radix-popper-content-wrapper] input')];
  const inp = inputs[inputs.length - 1];
  if (!inp) return false;
  inp.focus();
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(inp, value);
  inp.dispatchEvent(new Event('input', {bubbles: true}));
  return true;
}
"""


class MentorBulkUpdatePage(BasePage):
    PATH = "/mentors/bulk-update"

    HEADING = "xpath=//main//h1[normalize-space()='Mentor Bulk Update']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Mentor Bulk Update']/following-sibling::p[1]"
    SEARCH = "#bulk-update-search"
    MENTOR_FILTER = "#bulk-update-mentor"
    BATCH_FILTER = "#bulk-update-batch"
    RECENT = "xpath=//main//label[normalize-space()='Recently assigned only']"
    RECENT_BOX = "xpath=//main//label[normalize-space()='Recently assigned only']/preceding::input[@type='checkbox'][1] | //main//input[@type='checkbox'][following-sibling::*[normalize-space()='Recently assigned only'] or parent::label[normalize-space()='Recently assigned only']]"
    SELECT_ALL = "main input[aria-label='Select every student on this page']"
    ROW_BOXES = "main table tbody input[type='checkbox']"
    HEADERS = "main table thead th"
    LIVE = "main [aria-live]"
    EMPTY_CELL = "main table tbody td[colspan]"
    LOADING = "main [data-slot='list-loading']"
    CLEAR = "xpath=//main//button[normalize-space()='Clear']"
    UPDATE = "xpath=//main//button[normalize-space()='Update mentor']"
    DIALOG = "xpath=//*[@role='dialog'][.//h2[normalize-space()='Update Mentor']]"
    NEW_MENTOR = "#bulk-update-new-mentor"
    POPUP = "[data-radix-popper-content-wrapper]"
    OPTION = "[data-radix-popper-content-wrapper] [role='option']"

    EXPECTED_COLUMNS = ["", "NAME", "PHONE", "BATCH", "STATUS", "MENTOR"]
    EMPTY_SELECTION = "Tick students in the table to add them here."
    PAGE_SIZE = 100
    LOAD_TIMEOUT = 90  # the first load after logging in can take over a minute on dev

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        from urllib.parse import urlencode
        query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "MentorBulkUpdatePage":
        self.open_url(self.url(**params))
        return self.wait_until_loaded()

    def is_loading(self) -> bool:
        cell = self.loc(self.EMPTY_CELL)
        return self.exists(self.LOADING) or (bool(cell.count()) and "Loading" in cell.first.inner_text())

    def wait_until_loaded(self) -> "MentorBulkUpdatePage":
        self.wait_until(lambda: (self.exists(self.ROW_BOXES) or self.exists(self.EMPTY_CELL)) and not self.is_loading(),
                        "Mentor Bulk Update list did not load", timeout=self.LOAD_TIMEOUT)
        return self

    def query_params(self) -> dict[str, str]:
        from urllib.parse import parse_qs, urlparse
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    # --------------------------------------------------------------- reading
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def filter_label(self, which: str) -> str:
        return self.text_of(self.MENTOR_FILTER if which == "mentor" else self.BATCH_FILTER)

    def rows(self) -> list[dict]:
        return self.js(_READ_ROWS_JS)

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def total(self) -> int:
        m = re.search(r"of ([\d,]+)", self.live_text())
        return int(m.group(1).replace(",", "")) if m else 0

    def empty_message(self) -> str:
        cell = self.loc(self.EMPTY_CELL)
        return cell.first.inner_text().strip() if cell.count() else ""

    def selection_panel(self) -> str:
        text = self.text_of("main")
        start = text.find("Selected students")
        end = text.find("Update mentor", start)
        return text[start:end].strip() if start >= 0 else ""

    def selected_entries(self) -> list[str]:
        """['<name> · +91 98765 43210', ...] as listed in the panel."""
        return [line.strip() for line in self.selection_panel().split("\n") if " · " in line]

    def selected_count(self) -> int:
        m = re.search(r"Selected students\s*\(?(\d+)\)?", self.selection_panel())
        return int(m.group(1)) if m else 0

    def checked_count(self) -> int:
        return self.loc(f"{self.ROW_BOXES}:checked").count()

    def update_enabled(self) -> bool:
        return self.loc(self.UPDATE).first.is_enabled()

    # --------------------------------------------------------------- actions
    def _signature(self) -> str:
        return "|".join(r["name"] + r["batch"] for r in self.rows())

    def _after(self, action) -> "MentorBulkUpdatePage":
        before = (self.current_url(), self.live_text(), self._signature())
        action()
        self.try_wait(lambda: self.is_loading() or (self.current_url(), self.live_text(), self._signature()) != before,
                      self.timeout)
        return self.wait_until_loaded()

    def search(self, text: str) -> "MentorBulkUpdatePage":
        box = self.visible(self.SEARCH)

        def type_it():
            box.fill("")
            if text:
                box.press_sequentially(text)

        self._after(type_it)
        self.wait_until(lambda: self.query_params().get("q", "").strip() == text.strip(),
                        f"Search {text!r} never reached the URL", timeout=self.LOAD_TIMEOUT)
        return self.wait_until_loaded()

    def _open_picker(self, selector: str) -> None:
        self.visible(selector).click()
        self.wait_until(lambda: self.any_visible(self.OPTION) or self.any_visible(f"{self.POPUP} input"),
                        "Picker did not open")

    def picker_search(self, text: str) -> list[str]:
        self.js(_SET_POPUP_SEARCH_JS, text)
        self.page.wait_for_timeout(600)
        return [t.strip() for t in self.loc(self.OPTION).all_inner_texts()]

    def _choose(self, selector: str, name: str) -> None:
        self._open_picker(selector)
        if self.exists(f"{self.POPUP} input"):
            self.picker_search(name)
        option = self.loc(self.OPTION).filter(has_text=re.compile(rf"^\s*{re.escape(name)}\s*$")).first
        self._after(option.click)
        if self.try_wait(lambda: not self.any_visible(self.POPUP), 2) is None:
            self.press_escape()

    def filter_mentor(self, name: str) -> "MentorBulkUpdatePage":
        self._choose(self.MENTOR_FILTER, name)
        return self

    def filter_options(self, which: str, search: str = "") -> list[str]:
        self._open_picker(self.MENTOR_FILTER if which == "mentor" else self.BATCH_FILTER)
        options = self.picker_search(search) if search and self.exists(f"{self.POPUP} input") else \
            [t.strip() for t in self.loc(self.OPTION).all_inner_texts()]
        self.press_escape()
        return options

    def toggle_recent(self) -> "MentorBulkUpdatePage":
        return self._after(lambda: self.visible(self.RECENT).click())

    def tick(self, index: int) -> None:
        box = self.loc(self.ROW_BOXES).nth(index)
        before = self.selected_count()
        box.click()
        self.wait_until(lambda: self.selected_count() != before, "Ticking a row did not change the selection")

    def tick_all_on_page(self) -> None:
        self.visible(self.SELECT_ALL).click()
        self.wait_until(lambda: self.checked_count() == len(self.rows()), "Select all did not tick every row")

    def clear_selection(self) -> None:
        if self.any_visible(self.CLEAR):
            self.loc(self.CLEAR).first.click()
            self.wait_until(lambda: self.selected_count() == 0, "Clear did not empty the selection")

    def open_update_dialog(self) -> None:
        self.click(self.UPDATE)
        self.visible(self.DIALOG)

    def dialog_text(self) -> str:
        return self.text_of(self.DIALOG)

    def new_mentor_options(self, search: str) -> list[str]:
        self._open_picker(self.NEW_MENTOR)
        options = self.picker_search(search)
        self.press_escape()
        return options

    def cancel_dialog(self) -> None:
        self.loc(f"{self.DIALOG} >> xpath=.//button[normalize-space()='Cancel']").first.click()
        self.wait_until(lambda: not self.any_visible(self.DIALOG), "Update Mentor did not close")
