"""Page object for Mentors > Course Mentor Pool (/mentors/course-pool).

v3 (Nov 2026): "Each course's mentors. Auto Assign's Sync adds a course's
pool to its batches."
* Filters: #course-pool-course-search ("Course title", URL ?course=) and
  #course-pool-mentor-search ("Mentor name", URL ?mentor=). Both together
  narrow the list.
* Table ID (ascending), COURSE, STATUS (Live / Hidden), MENTORS (a chip per
  mentor with "Remove <name>", inactive ones marked "(inactive)", or "No
  mentors"), ACTIONS ("Add mentors to <course>"). Not sortable. 25 / 50 /
  100 per page (100 by default), First / Previous / Next / Last page,
  "Showing 1–100 of 297".
* Add -> "Add Mentors" dialog: "Auto Assign's Sync adds the pool's mentors to
  <course>'s batches." Multi-select #add-mentors ("Search & select mentors",
  "N mentors selected" plus the chosen names), Cancel / Add. Add with nothing
  chosen: "Choose at least one mentor." Mentors already in the pool and
  inactive mentors aren't offered. Saves with
  POST /course-mentor-pools/<course id>/mentors {"mentors": [ids]}.
* Remove (x on a chip) -> "Remove Mentor": "Remove <name> from the <course>
  pool? Batches already synced keep them; remove them in Auto Assign too if
  needed." Cancel / Remove. Saves with
  DELETE /course-mentor-pools/<course id>/mentors/<mentor id>.
* A failed save shows "Couldn't reach the server. Check your connection and
  try again." and keeps the dialog open.

Old dashboard (/staff-dashboard/course_mentor_pool/): the same 297 courses
and pools on one page; columns ID, Course, Registration ("Registration
Closed"), Mentors (x to delete), Actions (Add); "Add Mentor" and "Delete
Mentor" modals.

Pools change who students get as mentors, so this page object only saves
after ``block_writes()``: the browser then aborts every data-changing
request and records it in ``sent_writes``.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.children.length >= 5)
  .map(tr => {
    const c = [...tr.children];
    const chips = [...c[3].querySelectorAll('button[aria-label^="Remove "]')];
    return {
      id: c[0].innerText.trim(),
      course: c[1].innerText.trim(),
      status: c[2].innerText.trim(),
      mentors: chips.map(b => b.getAttribute('aria-label').slice('Remove '.length)),
      mentors_text: c[3].innerText.trim().replace(/\\s+/g, ' '),
      add_label: c[4].querySelector('button')?.getAttribute('aria-label') || '',
    };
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


class CourseMentorPoolPage(BasePage):
    PATH = "/mentors/course-pool"

    HEADING = "xpath=//main//h1[normalize-space()='Course Mentor Pool']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Course Mentor Pool']/following-sibling::p[1]"
    COURSE_SEARCH = "#course-pool-course-search"
    MENTOR_SEARCH = "#course-pool-mentor-search"
    HEADERS = "main table thead th"
    ROWS_READY = "main table tbody tr td:nth-child(5)"
    EMPTY = "main table tbody td[colspan]"
    LIVE = "main [aria-live]"
    LOADING = "main [data-slot='list-loading']"
    PAGE_SIZE_PICKER = "main [role='combobox']"
    FIRST_PAGE = "main button[aria-label='First page']"
    PREVIOUS_PAGE = "main button[aria-label='Previous page']"
    NEXT_PAGE = "main button[aria-label='Next page']"
    LAST_PAGE = "main button[aria-label='Last page']"

    DIALOG = "[role='dialog']"
    PICKER = "#add-mentors"
    POPUP = "[data-radix-popper-content-wrapper]"
    OPTION = "[data-radix-popper-content-wrapper] [role='option']"
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error']"
    # Found by label: the Remove button has no type attribute.
    SUBMIT = "xpath=//*[@role='dialog']//button[normalize-space()='Add' or normalize-space()='Remove']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    TOAST = "[data-sonner-toast]"

    DESCRIPTION_TEXT = "Each course's mentors. Auto Assign's Sync adds a course's pool to its batches."
    EXPECTED_COLUMNS = ["ID", "COURSE", "STATUS", "MENTORS", "ACTIONS"]
    STATUSES = {"Live", "Hidden"}
    PAGE_SIZES = ["25", "50", "100"]
    PAGE_SIZE = 100
    NO_MENTORS = "No mentors"
    NO_MATCH = "No courses match this search."
    PICKER_PLACEHOLDER = "Search & select mentors"
    PICKER_NO_MATCH = "No mentors match."
    EMPTY_ADD_ERROR = "Choose at least one mentor."
    SERVER_ERROR = "Couldn't reach the server. Check your connection and try again."
    LOAD_TIMEOUT = 60

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")
        self.sent_writes: list[str] = []
        self.guarded = False

    # ------------------------------------------------------------ safety net
    def block_writes(self) -> "CourseMentorPoolPage":
        """Abort every POST/PUT/PATCH/DELETE from now on and remember it."""

        def guard(route, request):
            if request.method in ("GET", "HEAD", "OPTIONS"):
                return route.continue_()
            self.sent_writes.append(f"{request.method} {urlparse(request.url).path} {request.post_data or ''}".strip())
            return route.abort()

        self.page.route("**/*", guard)
        self.guarded = True
        return self

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "CourseMentorPoolPage":
        self.open_url(self.url(**params))
        return self.wait_until_loaded()

    def is_loading(self) -> bool:
        cell = self.loc(self.EMPTY)
        return (self.exists(self.LOADING) or "Updating results" in self.live_text()
                or (bool(cell.count()) and "Loading" in cell.first.inner_text()))

    def wait_until_loaded(self) -> "CourseMentorPoolPage":
        self.wait_until(lambda: (self.exists(self.ROWS_READY) or self.exists(self.EMPTY)) and not self.is_loading(),
                        "Course Mentor Pool did not load", timeout=self.LOAD_TIMEOUT)
        return self

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    # --------------------------------------------------------------- the list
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

    def sortable_columns(self) -> list[str]:
        headers = self.loc(self.HEADERS)
        return [headers.nth(i).inner_text().strip().upper() for i in range(headers.count())
                if headers.nth(i).locator("button").count()]

    def rows(self) -> list[dict]:
        """[{'id', 'course', 'status', 'mentors': [names], 'mentors_text', 'add_label'}]"""
        return [] if self.is_empty() else self.js(_READ_ROWS_JS)

    def row(self, course_id: str) -> dict | None:
        return next((r for r in self.rows() if r["id"] == str(course_id)), None)

    def is_empty(self) -> bool:
        return not self.exists(self.ROWS_READY) and self.exists(self.EMPTY)

    def empty_message(self) -> str:
        cell = self.loc(self.EMPTY)
        return cell.first.inner_text().strip() if cell.count() else ""

    def button_enabled(self, selector: str) -> bool:
        return self.loc(selector).first.is_enabled()

    def all_rows(self) -> list[dict]:
        self.open()
        found = self.rows()
        while self.button_enabled(self.NEXT_PAGE):
            self.go(self.NEXT_PAGE)
            found += self.rows()
        return found

    # ---------------------------------------------------------- list actions
    def _signature(self) -> str:
        return "|".join(r["id"] for r in self.rows())

    def _after(self, action) -> "CourseMentorPoolPage":
        before = (self.current_url(), self.live_text(), self._signature())
        action()
        self.try_wait(lambda: self.is_loading()
                      or (self.current_url(), self.live_text(), self._signature()) != before, self.timeout)
        return self.wait_until_loaded()

    def _search(self, selector: str, param: str, text: str) -> "CourseMentorPoolPage":
        box = self.visible(selector)

        def type_it():
            box.click()
            box.fill("")
            if text:
                box.press_sequentially(text)

        self._after(type_it)
        self.wait_until(lambda: self.query_params().get(param, "").strip() == text.strip(),
                        f"Search {text!r} never reached the URL", timeout=self.LOAD_TIMEOUT)
        return self.wait_until_loaded()

    def search_course(self, text: str) -> "CourseMentorPoolPage":
        return self._search(self.COURSE_SEARCH, "course", text)

    def search_mentor(self, text: str) -> "CourseMentorPoolPage":
        return self._search(self.MENTOR_SEARCH, "mentor", text)

    def go(self, selector: str) -> "CourseMentorPoolPage":
        return self._after(lambda: self.loc(selector).first.click())

    def page_size_options(self) -> list[str]:
        self.loc(self.PAGE_SIZE_PICKER).last.click()
        self.wait_until(lambda: self.any_visible("[role='option']"), "Rows per page list did not open")
        options = [t.strip() for t in self.loc("[role='option']").all_inner_texts()]
        self.press_escape()
        return options

    def set_page_size(self, size: int) -> "CourseMentorPoolPage":
        def choose():
            self.loc(self.PAGE_SIZE_PICKER).last.click()
            self.loc("[role='option']").filter(has_text=re.compile(rf"^\s*{size}\s*$")).first.click()

        return self._after(choose)

    # ------------------------------------------------------------- dialogs
    def dialog_open(self) -> bool:
        return self.any_visible(self.DIALOG)

    def dialog_text(self) -> str:
        return " ".join(self.text_of(self.DIALOG).split())

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    def toasts(self) -> list[str]:
        return self.texts(self.TOAST)

    def cancel(self) -> None:
        self.click(self.CANCEL)
        self.wait_until(lambda: not self.dialog_open(), "Dialog did not close")

    def close_with_escape(self) -> None:
        self.press_escape()
        self.wait_until(lambda: not self.dialog_open(), "Dialog did not close")

    def press_submit(self) -> None:
        """Press Add / Remove in the dialog. Only after block_writes(), so nothing is saved."""
        if not self.guarded:
            raise AssertionError("Refusing to save without block_writes(): it would change a real pool")
        self.click(self.SUBMIT)

    # Add Mentors
    def open_add(self, course_id: str) -> None:
        row = self.row(course_id)
        self.click(f"main button[aria-label={self._css_string(row['add_label'])}]")
        self.wait_until(lambda: self.exists(self.PICKER), "Add Mentors did not load", timeout=self.LOAD_TIMEOUT)

    def picker_label(self) -> str:
        return self.text_of(self.PICKER)

    def chosen(self) -> list[str]:
        """Names listed under the picker after choosing."""
        text = self.text_of(self.DIALOG)
        after = text.split(self.picker_label(), 1)[-1]
        return [line.strip() for line in after.split("\n") if line.strip()
                and line.strip() not in ("Cancel", "Add", "Close", self.EMPTY_ADD_ERROR)]

    def _open_picker(self) -> None:
        if not self.any_visible(f"{self.POPUP} input"):
            self.visible(self.PICKER).click()
            self.wait_until(lambda: self.any_visible(f"{self.POPUP} input"), "Mentor picker did not open")

    def picker_options(self, search: str = "") -> list[str]:
        self._open_picker()
        self.js(_SET_POPUP_SEARCH_JS, search)
        self.page.wait_for_timeout(700)
        return [" ".join(t.split()) for t in self.loc(self.OPTION).all_inner_texts()]

    def picker_message(self) -> str:
        return " ".join(self.text_of(self.POPUP).split()) if self.any_visible(self.POPUP) else ""

    def pick(self, index: int) -> None:
        """Tick the option at ``index`` in the open picker (it stays open)."""
        self.loc(self.OPTION).nth(index).click()
        self.page.wait_for_timeout(300)

    def close_picker(self) -> None:
        if self.any_visible(self.POPUP):
            self.press_escape()
            self.wait_until(lambda: not self.any_visible(self.POPUP), "Picker did not close")

    # Remove Mentor
    def open_remove(self, mentor: str, course_id: str) -> None:
        row_selector = f"xpath=//main//table//tbody//tr[td[1][normalize-space()='{course_id}']]"
        self.loc(row_selector).first.locator(f"button[aria-label={self._css_string('Remove ' + mentor)}]").first.click()
        self.wait_until(lambda: "Remove Mentor" in self.text_of(self.DIALOG) if self.dialog_open() else False,
                        "Remove Mentor did not open")

    @staticmethod
    def _css_string(text: str) -> str:
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
