"""Page object for Mentors > Non Mentor Students (/mentors/non-mentor-students).

v3 (Nov 2026): "Students who have paid for a live premium enrolment but have no
mentor on any. Ignored students and batches are remembered in this browser only."
* Same list as Multi Mentor Students: tabs "Students" and "Ignored <N>"
  (URL ?view=ignored), search #non-mentor-search ("Name, phone or ID", URL ?q=),
  table ID, STUDENT, PHONE, BATCHES (one batch per line, no mentor), ACTIONS
  "Details" + "Ignore" / "Restore". Sorted by ID, newest first. 25/50/100 rows.
  The list loads with POST /non-mentor-students/search (a read).
* "Ignored Batches <n>" opens a dialog: "Ignored (n)" with Restore buttons, then
  "Batches with non-mentor students" (title, "ID 4378 · 56 students", Ignore),
  a search box ("Batch title or ID") and Done. The batches come from
  GET /non-mentor-students/batches.
* A student whose no-mentor batches are all ignored moves to the Ignored tab,
  where the batch shows an "Ignored" badge and the row says "Batch ignored"
  instead of Restore.
* Ignores are kept only in localStorage: "non-mentor-ignored-students" and
  "non-mentor-ignored-batches" (lists of ids). The old dashboard kept them in
  the browser too ("non_mentor_ignore_batch_ids").
"""

from __future__ import annotations

import re

from page.multi_mentor_students_page import MultiMentorStudentsPage
from page.student_details_page import StudentDetailsPage

IGNORED_STUDENTS_KEY = "non-mentor-ignored-students"
IGNORED_BATCHES_KEY = "non-mentor-ignored-batches"

_BATCH_ITEMS = re.compile(r"\n([^\n]+)\n+ID (\d+) · (\d+) students?")


class NonMentorStudentsPage(MultiMentorStudentsPage):
    PATH = "/mentors/non-mentor-students"
    SEARCH_API = "/non-mentor-students/search"
    IGNORED_KEYS = (IGNORED_STUDENTS_KEY, IGNORED_BATCHES_KEY)

    HEADING = "xpath=//main//h1[normalize-space()='Non Mentor Students']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Non Mentor Students']/following-sibling::p[1]"
    SEARCH = "#non-mentor-search"
    BATCHES_BUTTON = "xpath=//main//button[starts-with(normalize-space(),'Ignored Batches')]"
    DIALOG = "xpath=//*[@role='dialog'][.//h2[normalize-space()='Ignored Batches']]"
    DIALOG_SEARCH = "[role='dialog'] input"

    DESCRIPTION_TEXT = ("Students who have paid for a live premium enrolment but have no mentor on any. "
                        "Ignored students and batches are remembered in this browser only.")
    DIALOG_INTRO = ("Students whose paid enrolments without a mentor are all in ignored batches move to "
                    "the Ignored tab. Remembered in this browser only.")
    EMPTY_IGNORED = "No ignored students. Students you ignore, and those in ignored batches, show here."
    LOAD_TIMEOUT = 150  # the first load after logging in can take minutes on dev

    # --------------------------------------------------------------- search
    def search(self, text: str) -> "NonMentorStudentsPage":
        """Type, then press Enter: unlike Multi Mentor, this search only runs on Enter / Search."""
        box = self.visible(self.SEARCH)

        def submit():
            box.click()
            box.fill(text)
            box.press("Enter")

        self._after(submit)
        self.wait_until(lambda: self.query_params().get("q", "").strip() == text.strip(),
                        f"Search {text!r} never reached the URL", timeout=self.LOAD_TIMEOUT)
        return self.wait_until_loaded()

    # --------------------------------------------------------------- reading
    def rows(self) -> list[dict]:
        """Like Multi Mentor's rows, but each enrolment is {'batch', 'ignored'}
        (the "Ignored" badge on the Ignored tab), and 'actions' is the ACTIONS text."""
        rows = super().rows()
        actions = self.row_texts() if rows else []
        for row, action in zip(rows, actions):
            batches: list[dict] = []
            for e in row["enrolments"]:
                if e["batch"] == "Ignored" and batches:
                    batches[-1]["ignored"] = True
                else:
                    batches.append({"batch": e["batch"], "mentor": e["mentor"], "ignored": False})
            row["enrolments"] = batches
            row["actions"] = action
        return rows

    # ------------------------------------------------------- ignore storage
    def stored_ignored_batches(self) -> list[int]:
        return self.js(f"() => JSON.parse(localStorage.getItem('{IGNORED_BATCHES_KEY}') || '[]')")

    def batches_button_text(self) -> str:
        return " ".join(self.text_of(self.BATCHES_BUTTON).split())

    def row_texts(self) -> list[str]:
        """Each row's ACTIONS text (e.g. 'Details Batch ignored')."""
        return [" ".join(t.split()) for t in self.loc(f"{self.PANEL} table tbody tr td:nth-child(5)").all_inner_texts()]

    # -------------------------------------------------------- batches dialog
    def open_batches(self) -> "NonMentorStudentsPage":
        self.click(self.BATCHES_BUTTON)
        self.visible(self.DIALOG)
        self.wait_until(lambda: "Batches with non-mentor students" in self.dialog_text()
                        and ("ID " in self.dialog_text() or "No batches" in self.dialog_text()),
                        "Ignored Batches did not load", timeout=self.LOAD_TIMEOUT)
        return self

    def dialog_text(self) -> str:
        return self.text_of(self.DIALOG)

    def _sections(self) -> tuple[str, str]:
        text = "\n" + self.dialog_text()
        ignored, _, rest = text.partition("Batches with non-mentor students")
        return ignored, rest

    def ignored_batches(self) -> list[dict]:
        return [{"title": t.strip(), "id": i, "students": int(n)} for t, i, n in _BATCH_ITEMS.findall(self._sections()[0])]

    def batches(self) -> list[dict]:
        """The 'Batches with non-mentor students' part (not ignored)."""
        return [{"title": t.strip(), "id": i, "students": int(n)} for t, i, n in _BATCH_ITEMS.findall(self._sections()[1])]

    def search_batches(self, text: str) -> list[dict]:
        self.loc(self.DIALOG_SEARCH).first.fill(text)
        self.page.wait_for_timeout(700)
        return self.batches()

    def _dialog_button(self, label: str):
        return self.loc(f"{self.DIALOG} >> xpath=.//button[@aria-label={self.xpath_literal(label)}]").first

    def ignore_batch(self, title: str) -> None:
        before = len(self.ignored_batches())
        self._dialog_button(f"Ignore {title}").click()
        self.wait_until(lambda: len(self.ignored_batches()) == before + 1, f"Batch {title!r} was not ignored")

    def restore_batch(self, title: str) -> None:
        before = len(self.ignored_batches())
        self._dialog_button(f"Stop ignoring {title}").click()
        self.wait_until(lambda: len(self.ignored_batches()) == before - 1, f"Batch {title!r} was not restored")

    def close_batches(self, how: str = "done") -> "NonMentorStudentsPage":
        def close():
            if how == "escape":
                self.press_escape()
            else:
                self.loc(f"{self.DIALOG} >> xpath=.//button[normalize-space()='{'Done' if how == 'done' else 'Close'}']"
                         ).first.click()
            self.wait_until(lambda: not self.any_visible(self.DIALOG), "Ignored Batches did not close")

        return self._after(close)


def every_subscription(details: StudentDetailsPage) -> list[dict]:
    """Every premium subscription on a student page (Standard and Monthly tabs,
    every page of each): [{'tab', 'batch', 'status', 'mentor', 'paid', 'due'}].
    'mentor' is None when that tab has no Mentor field."""
    page = details.page
    page.wait_for_timeout(1500)  # the subscriptions table fills in after the heading
    tabs = page.locator("main [role='tab']")
    names = [" ".join(t.split()) for t in tabs.all_inner_texts()] or [""]
    found: list[dict] = []
    for i, name in enumerate(names):
        if name:
            tabs.nth(i).click()
            page.wait_for_timeout(1200)
        while True:
            for sub in details.premium():
                found.append({"tab": name.split(" (")[0], "batch": sub.name.strip(),
                              "status": sub.status.split("\n")[0].strip(), "mentor": sub.people.get("Mentor"),
                              "paid": sub.amount("Paid") if sub.payment.get("Paid") else 0,
                              "due": sub.amount("Due") if sub.payment.get("Due") else 0})
            nxt = page.locator("main button[aria-label='Next page']").first
            if not nxt.count() or not nxt.is_enabled():
                break
            before = [(x.name, x.dates.get("Created")) for x in details.premium()]
            nxt.click()
            if details.try_wait(lambda: [(x.name, x.dates.get("Created")) for x in details.premium()] != before,
                                details.timeout) is None:
                break
    return found


def has_no_mentor(sub: dict) -> bool:
    return sub["mentor"] in (None, "", "—")
