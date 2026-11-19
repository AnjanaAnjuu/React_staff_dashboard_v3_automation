"""Page object for the student search on the Students page (/students).

v3 has no search on the home page (/dashboard) or a quick-search shortcut,
so finding a student starts here, as on the old dashboard's Student Manager
(/staff-dashboard/student/manager/).

The search box:
* label "Search students", id ``student-search``, placeholder
  "Name, phone, EPS ID, city or pincode";
* filters as you type and keeps the term in the URL as ``?q=``;
* shows a "Clear" button while there is text;
* says "Showing 1–7 of 7 matching “term”" in the live region, or
  "No students matching “term”" with "No students match “term”." in the table.

Everything here only reads and searches. Nothing is changed on the server.
"""

from __future__ import annotations

import re
import time

from playwright.sync_api import Page

from page.students_page import StudentRow, StudentsPage


def digits(text: str) -> str:
    return re.sub(r"\D", "", text or "")


class HomeSearchStudentPage(StudentsPage):
    SEARCH = "#student-search"
    SEARCH_LABEL = "label[for='student-search']"
    CLEAR = "xpath=//main//button[normalize-space()='Clear']"
    PLACEHOLDER = "Name, phone, EPS ID, city or pincode"
    LABEL = "Search students"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, base_url, timeout)

    # ------------------------------------------------------------------ open
    def open_search(self, term: str) -> "HomeSearchStudentPage":
        """Open /students?q=<term> directly (like a shared link) and wait."""
        self.open(q=term)
        return self.wait_until_loaded()

    # --------------------------------------------------------------- reading
    def label_text(self) -> str:
        return self.text_of(self.SEARCH_LABEL)

    def placeholder(self) -> str:
        return self.visible(self.SEARCH).get_attribute("placeholder") or ""

    def accessible_name(self) -> str:
        """What a screen reader announces for the box (label wins over placeholder)."""
        return self.visible(self.SEARCH).evaluate(
            "el => (el.labels && el.labels.length ? el.labels[0].innerText : '')"
            " || el.getAttribute('aria-label') || el.placeholder || ''"
        ).strip()

    def has_clear_button(self) -> bool:
        return self.any_visible(self.CLEAR)

    def query_in_url(self) -> str:
        return self.query_params().get("q", "")

    def matching_text(self) -> str:
        """'Showing 1–7 of 7 matching “name”' or 'No students matching “x”'."""
        return self.live_text()

    def results(self) -> list[StudentRow]:
        return [] if self.is_empty() else self.rows()

    def eps_ids(self) -> list[str]:
        return [r.eps_id for r in self.results()]

    def finds(self, eps_id: str) -> bool:
        return eps_id.upper() in self.eps_ids()

    def table_has_html(self, tag: str = "b") -> bool:
        """True if search text was turned into real HTML anywhere in the list."""
        return self.exists(f"main table {tag}, main [aria-live] {tag}")

    @staticmethod
    def row_matches(row: StudentRow, term: str) -> bool:
        """Does the row show ``term`` in a searchable column?"""
        needle = term.strip().lower()
        shown = [row.eps_id, row.name, row.city, row.pincode, row.phone]
        if any(needle in (value or "").lower() for value in shown):
            return True
        term_digits = digits(needle)
        return bool(term_digits) and term_digits == needle.replace(" ", "") and term_digits in row.phone_digits

    # --------------------------------------------------------------- actions
    def clear(self) -> "HomeSearchStudentPage":
        self._after(lambda: self._click(self.visible(self.CLEAR)))
        self.wait_until(lambda: not self.query_in_url(), "Clear did not remove ?q= from the URL")
        return self.wait_until_loaded()

    def type_quickly(self, *terms: str, pause: float = 1.0) -> "HomeSearchStudentPage":
        """Type several terms one after another, ``pause`` seconds apart (long
        enough for each search to start, too short for a slow one to finish),
        the way someone corrects a search. Waits for the last one."""
        for term in terms[:-1]:
            self.type_without_waiting(term)
            time.sleep(pause)
        return self.search(terms[-1])
