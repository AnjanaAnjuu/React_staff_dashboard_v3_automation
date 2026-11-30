"""Page object for Mentors > Multi Mentor Students (/mentors/multi-mentor-students).

v3 (Nov 2026): "Students with more than one live premium enrolment that has a
mentor. Ignored students are remembered in this browser only."
* Tabs "Students" and "Ignored <N>" (URL ?view=ignored).
* Search #multi-mentor-search ("Name, phone or ID", URL ?q=), shared by both
  tabs. The list itself loads with POST /multi-mentor-students/search.
* Table ID, STUDENT, PHONE, BATCHES (one line per enrolment: "<batch> ·
  <mentor>"), ACTIONS: "Details" (link to /students/<id>) and "Ignore"
  ("Ignore <name>"); on the Ignored tab "Restore" ("Stop ignoring <name>").
  Not sortable. 25 / 50 / 100 per page (50 by default), First / Previous /
  Next / Last page, "Showing 1–50 of 698".
* Ignore / Restore have no confirmation and save only to localStorage
  ("multi-mentor-ignored-students": [ids]); another browser doesn't see them.
  The old dashboard did the same ("there is no ignore students ID").

On the student page (/students/<id>) Premium Subscriptions has "Standard (n)"
and "Monthly (n)" tabs. Standard rows show the Mentor; Monthly rows don't.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage
from page.student_details_page import StudentDetailsPage

IGNORED_KEY = "multi-mentor-ignored-students"

_READ_ROWS_JS = """
() => {
  const panel = document.querySelector('main [role=tabpanel][data-state=active]') || document.querySelector('main');
  return [...panel.querySelectorAll('table tbody tr')]
    .filter(tr => tr.children.length >= 5)
    .map(tr => {
      const c = [...tr.children];
      const lines = c[3].innerText.split('\\n').map(s => s.trim()).filter(Boolean);
      return {
        id: c[0].innerText.trim(), name: c[1].innerText.trim(), phone: c[2].innerText.trim(),
        enrolments: lines.map(l => { const i = l.lastIndexOf(' · ');
                                     return i < 0 ? {batch: l, mentor: ''} : {batch: l.slice(0, i), mentor: l.slice(i + 3)}; }),
        details_href: tr.querySelector('a')?.getAttribute('href') || '',
        details_label: tr.querySelector('a')?.getAttribute('aria-label') || '',
        buttons: [...tr.querySelectorAll('button')].map(b => ({text: b.innerText.trim(), label: b.getAttribute('aria-label') || ''})),
      };
    });
}
"""


class MultiMentorStudentsPage(BasePage):
    PATH = "/mentors/multi-mentor-students"
    SEARCH_API = "/multi-mentor-students/search"  # the list's POST; a read
    IGNORED_KEYS = (IGNORED_KEY,)

    HEADING = "xpath=//main//h1[normalize-space()='Multi Mentor Students']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Multi Mentor Students']/following-sibling::p[1]"
    SEARCH = "#multi-mentor-search"
    TABS = "main [role='tab']"
    STUDENTS_TAB = "xpath=//main//*[@role='tab'][starts-with(normalize-space(),'Students')]"
    IGNORED_TAB = "xpath=//main//*[@role='tab'][starts-with(normalize-space(),'Ignored')]"
    PANEL = "main [role='tabpanel'][data-state='active']"
    HEADERS = "main [role='tabpanel'][data-state='active'] table thead th"
    ROWS_READY = "main [role='tabpanel'][data-state='active'] table tbody tr td:nth-child(5)"
    EMPTY = "main [role='tabpanel'][data-state='active'] table tbody td[colspan]"
    LIVE = "main [role='tabpanel'][data-state='active'] [aria-live]"
    ERROR = "xpath=//main//*[normalize-space()=\"Students couldn't be loaded.\"]"
    PAGE_SIZE_PICKER = "main [role='tabpanel'][data-state='active'] [role='combobox']"
    PREVIOUS_PAGE = "main [role='tabpanel'][data-state='active'] button[aria-label='Previous page']"
    NEXT_PAGE = "main [role='tabpanel'][data-state='active'] button[aria-label='Next page']"
    LAST_PAGE = "main [role='tabpanel'][data-state='active'] button[aria-label='Last page']"

    DESCRIPTION_TEXT = ("Students with more than one live premium enrolment that has a mentor. "
                        "Ignored students are remembered in this browser only.")
    EXPECTED_COLUMNS = ["ID", "STUDENT", "PHONE", "BATCHES", "ACTIONS"]
    PAGE_SIZES = ["25", "50", "100"]
    PAGE_SIZE = 50
    LOAD_TIMEOUT = 90

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")
        self.sent_writes: list[str] = []

    # ------------------------------------------------------------ safety net
    def block_writes(self) -> "MultiMentorStudentsPage":
        """Abort data-changing requests. The list's own POST .../search is a read and is let through."""

        def guard(route, request):
            path = urlparse(request.url).path
            if request.method in ("GET", "HEAD", "OPTIONS") or path.endswith(self.SEARCH_API):
                return route.continue_()
            self.sent_writes.append(f"{request.method} {path}")
            return route.abort()

        self.page.route("**/*", guard)
        return self

    # ------------------------------------------------------- ignore storage
    def stored_ignored(self) -> list[int]:
        return self.js(f"() => JSON.parse(localStorage.getItem('{self.IGNORED_KEYS[0]}') || '[]')")

    def clear_ignored(self) -> None:
        for key in self.IGNORED_KEYS:
            self.js(f"() => localStorage.removeItem('{key}')")

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "MultiMentorStudentsPage":
        self.open_url(self.url(**params))
        return self.wait_until_loaded()

    def is_loading(self) -> bool:
        cell = self.loc(self.EMPTY)
        return ("Updating results" in self.live_text()
                or (bool(cell.count()) and "Loading" in cell.first.inner_text()))

    def wait_until_loaded(self) -> "MultiMentorStudentsPage":
        self.wait_until(lambda: (self.exists(self.ROWS_READY) or self.exists(self.EMPTY) or self.exists(self.ERROR))
                        and not self.is_loading(), "Multi Mentor Students did not load", timeout=self.LOAD_TIMEOUT)
        return self

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    # --------------------------------------------------------------- reading
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def tab_labels(self) -> list[str]:
        return [" ".join(t.split()) for t in self.loc(self.TABS).all_inner_texts()]

    def active_tab(self) -> str:
        return " ".join(self.text_of("main [role='tab'][aria-selected='true']").split())

    def ignored_count(self) -> int:
        m = re.search(r"Ignored\s*(\d+)", " ".join(self.tab_labels()))
        return int(m.group(1)) if m else 0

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
        return [] if self.is_empty() else self.js(_READ_ROWS_JS)

    def ids(self) -> list[str]:
        return [r["id"] for r in self.rows()]

    def is_empty(self) -> bool:
        return not self.exists(self.ROWS_READY) and self.exists(self.EMPTY)

    def empty_message(self) -> str:
        cell = self.loc(self.EMPTY)
        return cell.first.inner_text().strip() if cell.count() else ""

    def button_enabled(self, selector: str) -> bool:
        return self.loc(selector).first.is_enabled()

    def all_rows(self) -> list[dict]:
        """Every student on the current tab, read 100 at a time."""
        self.set_page_size(100)
        found = self.rows()
        while self.button_enabled(self.NEXT_PAGE):
            self.go(self.NEXT_PAGE)
            found += self.rows()
        return found

    # --------------------------------------------------------------- actions
    def _signature(self) -> str:
        return "|".join(self.ids())

    def _after(self, action) -> "MultiMentorStudentsPage":
        before = (self.current_url(), self.live_text(), self._signature(), " ".join(self.tab_labels()))
        action()
        self.try_wait(lambda: self.is_loading() or (self.current_url(), self.live_text(), self._signature(),
                                                    " ".join(self.tab_labels())) != before, self.timeout)
        return self.wait_until_loaded()

    def search(self, text: str) -> "MultiMentorStudentsPage":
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

    def go(self, selector: str) -> "MultiMentorStudentsPage":
        return self._after(lambda: self.loc(selector).first.click())

    def show_tab(self, which: str) -> "MultiMentorStudentsPage":
        tab = self.STUDENTS_TAB if which == "students" else self.IGNORED_TAB
        if self.loc(tab).first.get_attribute("aria-selected") == "true":
            return self
        return self._after(lambda: self.loc(tab).first.click())

    def page_size_options(self) -> list[str]:
        self.loc(self.PAGE_SIZE_PICKER).last.click()
        self.wait_until(lambda: self.any_visible("[role='option']"), "Rows per page list did not open")
        options = [t.strip() for t in self.loc("[role='option']").all_inner_texts()]
        self.press_escape()
        return options

    def set_page_size(self, size: int) -> "MultiMentorStudentsPage":
        def choose():
            self.loc(self.PAGE_SIZE_PICKER).last.click()
            self.loc("[role='option']").filter(has_text=re.compile(rf"^\s*{size}\s*$")).first.click()

        return self._after(choose)

    def _row_button(self, student_id: str, label_start: str):
        row = self.loc(f"xpath=//main//*[@role='tabpanel'][@data-state='active']//table//tbody//tr"
                       f"[td[1][normalize-space()='{student_id}']]").first
        return row.locator(f"button[aria-label^='{label_start}']").first

    def ignore(self, student_id: str) -> "MultiMentorStudentsPage":
        return self._after(lambda: self._row_button(student_id, "Ignore ").click())

    def restore(self, student_id: str) -> "MultiMentorStudentsPage":
        return self._after(lambda: self._row_button(student_id, "Stop ignoring ").click())

    def open_details(self, student_id: str) -> StudentDetailsPage:
        self.loc(f"xpath=//main//*[@role='tabpanel'][@data-state='active']//table//tbody//tr"
                 f"[td[1][normalize-space()='{student_id}']]//a").first.click()
        details = StudentDetailsPage(self.page, self.base_url, self.timeout)
        self.wait_until(lambda: self.exists(StudentDetailsPage.READY), "Student page did not open",
                        timeout=self.LOAD_TIMEOUT)
        return details


def student_subscriptions(details: StudentDetailsPage) -> dict[str, dict]:
    """Every premium subscription on a student page, from both the Standard and
    Monthly tabs: {batch: {'tab', 'status', 'mentor'}}; 'mentor' is None when
    that tab has no Mentor field."""
    page = details.page
    page.wait_for_timeout(1500)  # the subscriptions table fills in after the heading
    tabs = page.locator("main section [role='tab'], main [role='tab']")
    names = [" ".join(t.split()) for t in tabs.all_inner_texts()]
    out: dict[str, dict] = {}
    for i, name in enumerate(names or [""]):
        if name:
            tabs.nth(i).click()
            page.wait_for_timeout(1200)
        for sub in details.premium():
            out[sub.name.strip()] = {"tab": name.split(" (")[0], "status": sub.status.split("\n")[0].strip(),
                                     "mentor": sub.people.get("Mentor")}
    return out
