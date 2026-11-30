"""Page object for Mentors > Merge (/mentors/merge).

v3 (Nov 2026):
* List: "Merge Mentors" / "Active mentors. Merge one into another to move all
  their students across." Search #mentors-search ("Name, username or ID",
  URL ?q=). Table #, CREATED, NAME (default, A to Z), USERNAME, all sortable
  (?sort=id|created|username, ?dir=asc|desc). 25 / 50 / 100 per page
  (?pageSize=), First / Previous / Next / Last page, "Showing 1–50 of 430".
* "Merge Mentors" button opens a dialog: "Moves every active and expired
  enrolment of one mentor to another." Source (#merge-source, "The mentor
  whose students move.") and Target (#merge-target, "The mentor who takes
  them over.") pickers with search; options show "<name> #<id>"; the source
  mentor isn't offered as target. Cancel / Continue. Continue with nothing
  chosen shows "Choose the mentor to merge." and "Choose the mentor to merge
  into." Continue with both chosen shows a confirm step: "Move all active and
  expired enrolments of <source> to <target>? This can't be undone." with
  Back / Merge mentors.

Old dashboard (/staff-dashboard/mentor_manager/): DataTable #, Created, Name,
Username (10 per page, # ascending) and a "Merge Mentors" modal with Source
("This Mentor will be deleted ... irreversible") and Target selects.

Merging can't be undone, so this page object never presses "Merge mentors".
``block_writes()`` also stops the browser sending any data-changing request,
so a test can prove nothing was sent.
"""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.children.length >= 4)
  .map(tr => { const c = [...tr.children].map(td => td.innerText.trim());
               return {id: c[0], created: c[1], name: c[2], username: c[3]}; })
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


def parse_created(text: str) -> datetime:
    return datetime.strptime(text.strip(), "%d %b %Y, %I:%M %p")


def split_option(text: str) -> tuple[str, str]:
    """'anjana\\n#707773' -> ('anjana', '707773')."""
    m = re.match(r"^(.*?)\s*#(\d+)\s*$", text.strip(), re.S)
    return (m.group(1).strip(), m.group(2)) if m else (text.strip(), "")


class MergeMentorsPage(BasePage):
    PATH = "/mentors/merge"

    HEADING = "xpath=//main//h1[normalize-space()='Merge Mentors']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Merge Mentors']/following-sibling::p[1]"
    OPEN_BUTTON = "xpath=//main//button[normalize-space()='Merge Mentors']"
    SEARCH = "#mentors-search"
    HEADERS = "main table thead th"
    ROW_CELLS = "main table tbody tr td:nth-child(4)"
    EMPTY = "main table tbody td[colspan]"
    LIVE = "main [aria-live]"
    LOADING = "main [data-slot='list-loading']"
    PAGE_SIZE_PICKER = "main [role='combobox']"
    FIRST_PAGE = "main button[aria-label='First page']"
    PREVIOUS_PAGE = "main button[aria-label='Previous page']"
    NEXT_PAGE = "main button[aria-label='Next page']"
    LAST_PAGE = "main button[aria-label='Last page']"

    DIALOG = "[role='dialog']"
    SOURCE = "#merge-source"
    TARGET = "#merge-target"
    POPUP = "[data-radix-popper-content-wrapper]"
    OPTION = "[data-radix-popper-content-wrapper] [role='option']"
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error']"
    CONTINUE = "xpath=//*[@role='dialog']//button[normalize-space()='Continue']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    BACK = "xpath=//*[@role='dialog']//button[normalize-space()='Back']"
    MERGE = "xpath=//*[@role='dialog']//button[normalize-space()='Merge mentors']"

    DESCRIPTION_TEXT = "Active mentors. Merge one into another to move all their students across."
    DIALOG_TEXT = "Moves every active and expired enrolment of one mentor to another."
    # Shown under Source on the old dashboard; v3 should show it too (BUG-MM-2).
    TRANSFER_WARNING = "All students of this mentor will be transferred and it is irreversible."
    PLACEHOLDER = "Search & select mentor"
    EMPTY_ERRORS = ["Choose the mentor to merge.", "Choose the mentor to merge into."]
    EXPECTED_COLUMNS = ["#", "CREATED", "NAME", "USERNAME"]
    PAGE_SIZES = ["25", "50", "100"]
    PAGE_SIZE = 50
    LOAD_TIMEOUT = 60

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")
        self.sent_writes: list[str] = []

    # ------------------------------------------------------------ safety net
    def block_writes(self) -> "MergeMentorsPage":
        """Abort every POST/PUT/PATCH/DELETE from now on and remember it."""

        def guard(route, request):
            if request.method in ("GET", "HEAD", "OPTIONS"):
                return route.continue_()
            self.sent_writes.append(f"{request.method} {request.url}")
            return route.abort()

        self.page.route("**/*", guard)
        return self

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "MergeMentorsPage":
        self.open_url(self.url(**params))
        return self.wait_until_loaded()

    def is_loading(self) -> bool:
        cell = self.loc(self.EMPTY)
        return (self.exists(self.LOADING) or "Updating results" in self.live_text()
                or (bool(cell.count()) and "Loading" in cell.first.inner_text()))

    def wait_until_loaded(self) -> "MergeMentorsPage":
        self.wait_until(lambda: (self.exists(self.ROW_CELLS) or self.exists(self.EMPTY)) and not self.is_loading(),
                        "Mentor list did not load", timeout=self.LOAD_TIMEOUT)
        return self

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    # ------------------------------------------------------------- the list
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def showing(self) -> tuple[int, int, int] | None:
        m = re.search(r"Showing ([\d,]+)\D+?([\d,]+) of ([\d,]+)", self.live_text())
        return tuple(int(g.replace(",", "")) for g in m.groups()) if m else None

    def total(self) -> int:
        s = self.showing()
        return s[2] if s else 0

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def sort_state(self) -> dict[str, str]:
        headers = self.loc(self.HEADERS)
        out = {}
        for i in range(headers.count()):
            sort = headers.nth(i).get_attribute("aria-sort")
            if sort in ("ascending", "descending"):
                out[headers.nth(i).inner_text().strip().upper()] = sort
        return out

    def rows(self) -> list[dict]:
        return [] if self.is_empty() else self.js(_READ_ROWS_JS)

    def is_empty(self) -> bool:
        return not self.exists(self.ROW_CELLS) and self.exists(self.EMPTY)

    def empty_message(self) -> str:
        cell = self.loc(self.EMPTY)
        return cell.first.inner_text().strip() if cell.count() else ""

    def button_enabled(self, selector: str) -> bool:
        return self.loc(selector).first.is_enabled()

    def all_mentors(self) -> list[dict]:
        """Every mentor, read 100 at a time."""
        self.open(pageSize=100)
        found = self.rows()
        while self.button_enabled(self.NEXT_PAGE):
            self.go(self.NEXT_PAGE)
            found += self.rows()
        return found

    # -------------------------------------------------------- list actions
    def _signature(self) -> str:
        return "|".join(r["id"] for r in self.rows())

    def _after(self, action) -> "MergeMentorsPage":
        before = (self.current_url(), self.live_text(), self._signature())
        action()
        self.try_wait(lambda: self.is_loading()
                      or (self.current_url(), self.live_text(), self._signature()) != before, self.timeout)
        return self.wait_until_loaded()

    def search(self, text: str) -> "MergeMentorsPage":
        box = self.visible(self.SEARCH)

        def type_it():
            box.click()
            box.fill("")
            if text:
                box.press_sequentially(text)

        self._after(type_it)
        self.wait_until(lambda: self.query_params().get("q", "").strip() == text.strip(),
                        f"Search {text!r} never reached the URL", timeout=self.LOAD_TIMEOUT)
        return self.wait_until_loaded()

    def sort_by(self, column: str) -> "MergeMentorsPage":
        headers = self.loc(self.HEADERS)
        index = next(i for i in range(headers.count()) if headers.nth(i).inner_text().strip().upper() == column.upper())
        return self._after(lambda: headers.nth(index).locator("button").first.click())

    def go(self, selector: str) -> "MergeMentorsPage":
        return self._after(lambda: self.loc(selector).first.click())

    def page_size_options(self) -> list[str]:
        self.loc(self.PAGE_SIZE_PICKER).last.click()
        self.wait_until(lambda: self.any_visible("[role='option']"), "Rows per page list did not open")
        options = [t.strip() for t in self.loc("[role='option']").all_inner_texts()]
        self.press_escape()
        return options

    def set_page_size(self, size: int) -> "MergeMentorsPage":
        def choose():
            self.loc(self.PAGE_SIZE_PICKER).last.click()
            self.loc("[role='option']").filter(has_text=re.compile(rf"^\s*{size}\s*$")).first.click()

        return self._after(choose)

    # ------------------------------------------------------------- dialog
    def open_dialog(self) -> "MergeMentorsPage":
        self.click(self.OPEN_BUTTON)
        self.visible(self.SOURCE)
        return self

    def dialog_open(self) -> bool:
        return self.any_visible(self.DIALOG)

    def dialog_text(self) -> str:
        return self.text_of(self.DIALOG)

    def label(self, which: str) -> str:
        return self.text_of(self.SOURCE if which == "source" else self.TARGET)

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    def invalid(self, which: str) -> bool:
        return self.loc(self.SOURCE if which == "source" else self.TARGET).first.get_attribute("aria-invalid") == "true"

    def _open_picker(self, which: str) -> None:
        self.visible(self.SOURCE if which == "source" else self.TARGET).click()
        self.wait_until(lambda: self.any_visible(f"{self.POPUP} input"), f"The {which} picker did not open")

    def options(self, which: str, search: str = "", keep_open: bool = False) -> list[tuple[str, str]]:
        """[(name, id)] offered in a picker, optionally after typing a search."""
        self._open_picker(which)
        self.js(_SET_POPUP_SEARCH_JS, search)
        self.page.wait_for_timeout(700)
        found = [split_option(t) for t in self.loc(self.OPTION).all_inner_texts()]
        if not keep_open:
            self.press_escape()
            self.wait_until(lambda: not self.any_visible(self.POPUP), "Picker did not close")
        return found

    def choose(self, which: str, mentor_id: str, search: str) -> None:
        """Pick the mentor with this ID (search by name, ID or username)."""
        options = self.options(which, search, keep_open=True)
        index = next((i for i, (_, oid) in enumerate(options) if oid == str(mentor_id)), None)
        if index is None:
            raise AssertionError(f"Mentor #{mentor_id} not offered as {which} for {search!r}: {options}")
        self.loc(self.OPTION).nth(index).click()
        self.wait_until(lambda: not self.any_visible(self.POPUP), "Picker did not close")

    def press_continue(self) -> None:
        self.click(self.CONTINUE)
        self.wait_until(lambda: self.errors() or self.any_visible(self.MERGE), "Continue did nothing")

    def on_confirm_step(self) -> bool:
        return self.any_visible(self.MERGE)

    def back(self) -> None:
        self.click(self.BACK)
        self.visible(self.SOURCE)

    def cancel(self) -> None:
        self.click(self.CANCEL)
        self.wait_until(lambda: not self.dialog_open(), "Merge Mentors did not close")

    def close_with_escape(self) -> None:
        self.press_escape()
        self.wait_until(lambda: not self.dialog_open(), "Merge Mentors did not close")
