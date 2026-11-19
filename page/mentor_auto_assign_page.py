"""Page objects for Mentors > Auto Assign and Enrolments > Joined Today.

Auto Assign (/mentors/auto-assign): running premium batches and the mentors
their new students are shared out between.
* Search by batch title (?batch=) and by mentor name (?mentor=).
* Table: ID, TITLE, REGISTRATION (Open/Closed), MENTORS, ACTIONS.
* Each mentor has a "Remove <name>" button; inactive ones show "(inactive)".
* Row actions: "Add mentors to <batch>" and "Sync course mentors to <batch>".
* Dialogs: Add Mentors (multi-select + Add), Sync Course Mentors (Sync),
  Remove Mentor (Remove). All have Cancel.

Joined Today (/enrolments/joined-today): premium enrolments activated today,
with a MENTOR column.

Only add_mentors(), remove_mentor() and sync() change data.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from urllib.parse import urlencode

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_BATCHES_JS = """
() => [...document.querySelectorAll('main table tbody tr')].filter(tr => tr.children.length >= 5).map(tr => {
  const c = tr.children;
  const mentors = [...c[3].querySelectorAll('li')].map(li => ({
    name: li.childNodes[0].textContent.trim(),
    inactive: /\\(inactive\\)/.test(li.textContent),
  }));
  return {id: c[0].textContent.trim(), title: c[1].textContent.trim(),
          registration: c[2].textContent.trim(), mentors,
          mentors_text: c[3].textContent.trim()};
})
"""

_READ_JOINED_JS = """
() => [...document.querySelectorAll('main table tbody tr')].filter(tr => tr.querySelector('a[href^="/students/"]'))
  .map(tr => ({name: tr.children[2].textContent.trim(), batch: tr.children[4].textContent.trim(),
               mentor: tr.children[6].textContent.trim(),
               student_id: tr.querySelector('a[href^="/students/"]').getAttribute('href').split('/').pop()}))
"""

OPTION = "[role='option']"


@dataclass
class BatchRow:
    id: str
    title: str
    registration: str
    mentors: list[dict]
    mentors_text: str

    @property
    def active_mentors(self) -> list[str]:
        return [m["name"] for m in self.mentors if not m["inactive"]]

    @property
    def mentor_names(self) -> list[str]:
        return [m["name"] for m in self.mentors]


class _ListPage(BasePage):
    PATH = ""
    LIVE = "main [aria-live]"
    LOADING = "main [data-slot='list-loading']"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params):
        self.open_url(self.url(**params))
        return self

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def wait_until_loaded(self):
        self.wait_until(
            lambda: self.exists("main table tbody tr")
            and not self.exists(self.LOADING)
            and "Updating results" not in self.live_text(),
            f"{self.PATH} did not finish loading",
        )
        return self

    def total(self) -> int:
        m = re.search(r"of ([\d,]+)", self.live_text())
        return int(m.group(1).replace(",", "")) if m else 0

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc("main table thead th").all_inner_texts()]

    def empty_text(self) -> str:
        cells = self.loc("main table tbody td[colspan]")
        return cells.first.inner_text().strip() if cells.count() else ""


class AutoAssignPage(_ListPage):
    PATH = "/mentors/auto-assign"
    HEADING = "xpath=//main//h1[normalize-space()='Mentor Auto Assign']"
    BATCH_SEARCH = "main input[placeholder='Batch title']"
    MENTOR_SEARCH = "main input[placeholder='Mentor name']"
    DIALOG = "[role='dialog'], [role='alertdialog']"
    EXPECTED_COLUMNS = ["ID", "TITLE", "REGISTRATION", "MENTORS", "ACTIONS"]

    # ---------------------------------------------------------------- reading
    def batches(self) -> list[BatchRow]:
        return [BatchRow(**r) for r in self.js(_READ_BATCHES_JS)]

    def batch(self, title: str) -> BatchRow:
        """Search for a batch title and return the row whose title matches exactly."""
        self.open(batch=title).wait_until_loaded()
        for row in self.batches():
            if row.title == title:
                return row
        raise AssertionError(f"Batch {title!r} not found on Auto Assign")

    def search(self, batch: str = "", mentor: str = "") -> "AutoAssignPage":
        for selector, value in ((self.BATCH_SEARCH, batch), (self.MENTOR_SEARCH, mentor)):
            box = self.visible(selector)
            if box.input_value() == value:
                continue
            box.click()
            box.fill("")
            if value:
                box.press_sequentially(value)
        key = "batch" if batch else "mentor" if mentor else None
        if key:
            self.wait_until(lambda: f"{key}=" in self.page.url, "Search didn't reach the URL")
        time.sleep(1)  # the search waits for typing to pause
        return self.wait_until_loaded()

    # ---------------------------------------------------------------- dialogs
    def _row_button(self, label: str):
        button = self.loc(f"xpath=//main//button[@aria-label={self.xpath_literal(label)}]").first
        self.wait_until(lambda: button.count(), f"No button {label!r}")
        return button

    def _dialog(self):
        found = self.visible_items(self.DIALOG)
        return found[-1] if found else None

    def dialog_open(self) -> bool:
        return self._dialog() is not None

    def dialog_text(self) -> str:
        return self._dialog().inner_text()

    def dialog_errors(self) -> list[str]:
        dialog = self._dialog()
        if dialog is None:
            return []
        return [t.strip() for t in dialog.locator("[data-slot='field-error'], [role='alert']").all_inner_texts()
                if t.strip()]

    def focused_text(self) -> str:
        return self.js("() => (document.activeElement && document.activeElement.innerText || '').trim()")

    def _click_in_dialog(self, text: str) -> None:
        self._dialog().locator(f"xpath=.//button[normalize-space()={self.xpath_literal(text)}]").first.click()

    def cancel_dialog(self) -> None:
        self._click_in_dialog("Cancel")
        self.wait_until(lambda: not self.dialog_open())

    def escape_dialog(self) -> None:
        self.press_escape()
        self.wait_until(lambda: not self.dialog_open())

    def _open_row_dialog(self, label: str) -> "AutoAssignPage":
        self._row_button(label).click()
        self.wait_until(self.dialog_open)
        return self

    def open_add_mentors(self, batch_title: str) -> "AutoAssignPage":
        return self._open_row_dialog(f"Add mentors to {batch_title}")

    def open_sync(self, batch_title: str) -> "AutoAssignPage":
        return self._open_row_dialog(f"Sync course mentors to {batch_title}")

    def open_remove(self, mentor_name: str) -> "AutoAssignPage":
        return self._open_row_dialog(f"Remove {mentor_name}")

    def mentor_options(self) -> list[str]:
        """Open the mentor picker in the Add Mentors dialog and list the options."""
        self._dialog().locator("[role='combobox']").first.click()
        options = self.wait_until(lambda: [t.strip() for t in self.loc(OPTION).all_inner_texts()] or False)
        self.press_escape()
        return options

    def press_add_without_choosing(self) -> list[str]:
        self._click_in_dialog("Add")
        self.wait_until(self.dialog_errors, "No error for an empty mentor choice")
        return self.dialog_errors()

    # ----------------------------------------------------------- data change
    def add_mentors(self, batch_title: str, mentors: list[str]) -> None:
        """CHANGES DATA. Add mentors to a batch."""
        self.open_add_mentors(batch_title)
        self._dialog().locator("[role='combobox']").first.click()
        for name in mentors:
            search = self.loc("[cmdk-input], [data-radix-popper-content-wrapper] input")
            if search.count():
                search.first.fill(name)
            options = self.loc(OPTION)
            option = self.wait_until(
                lambda: next((options.nth(i) for i in range(options.count())
                              if options.nth(i).inner_text().strip() == name), False),
                f"Mentor {name!r} not in the picker")
            option.click()
        self.press_escape()
        self._click_in_dialog("Add")
        self.wait_until(lambda: not self.dialog_open() or self.dialog_errors())
        if self.dialog_open():
            raise AssertionError(f"Add mentors failed: {self.dialog_errors()}")

    def remove_mentor(self, mentor_name: str) -> None:
        """CHANGES DATA. Remove a mentor from the batch row on screen."""
        self.open_remove(mentor_name)
        self._click_in_dialog("Remove")
        self.wait_until(lambda: not self.dialog_open() or self.dialog_errors())
        if self.dialog_open():
            raise AssertionError(f"Remove failed: {self.dialog_errors()}")

    def sync(self, batch_title: str) -> None:
        """CHANGES DATA. Add every course-pool mentor to the batch."""
        self.open_sync(batch_title)
        self._click_in_dialog("Sync")
        self.wait_until(lambda: not self.dialog_open())


class JoinedTodayPage(_ListPage):
    PATH = "/enrolments/joined-today"
    HEADING = "xpath=//main//h1[normalize-space()='Joined Today']"
    EXPECTED_COLUMNS = ["ACTIVATION DATE", "CREATED DATE", "NAME", "PHONE", "BATCH", "FEE", "MENTOR", "ACTIONS"]

    def rows(self) -> list[dict]:
        return self.js(_READ_JOINED_JS)

    def wait_until_loaded(self):
        self.wait_until(
            lambda: (self.exists("main table tbody a[href^='/students/']") or self.empty_text())
            and not self.exists(self.LOADING),
            "Joined Today did not load",
        )
        return self

    def rows_for(self, student_id: str) -> list[dict]:
        return [r for r in self.rows() if r["student_id"] == str(student_id)]


def mentor_name_only(text: str) -> str:
    """'Manju p (EP3647634)' -> 'Manju p'."""
    return re.sub(r"\s*\(EP\w*\)\s*$", "", text or "").strip()
