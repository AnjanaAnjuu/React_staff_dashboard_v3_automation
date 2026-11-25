"""Page object for a student's Staff Activities: /students/<id>/staff-activities.

v3 (Nov 2026): h1 "Staff Activities", "What staff did on EPS<id>'s account,
newest first.", Back link, "Dates" range picker (default "All dates") and
"Tags" menu, table WHEN, STAFF, ACTIVITY (a readable tag over the text, with
" · <remarks>" when there are remarks), 50 rows per page. Empty: "No staff
activity on this account.". Activities with no staff member (system events)
show "Deleted account" in STAFF.

Old dashboard (/staff-dashboard/staff/activities/<id>/): From and To dates, a
"Select Tag" list with 6 tags, three columns (time, staff or "None", tag and
text), 100 per page.

Shares dates/tags/paging with StudentActivityPage. Read-only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from page.student_activity_page import StudentActivityPage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.children.length >= 3)
  .map(tr => {
    const cell = tr.children[2];
    const label = cell.querySelector('[data-slot=badge]');
    const lines = cell.innerText.split('\\n').map(s => s.trim()).filter(Boolean);
    return {when: tr.children[0].innerText.trim(), staff: tr.children[1].innerText.trim(),
            kind: label ? label.innerText.trim() : (lines[0] || ''), text: lines.slice(1).join(' ')};
  })
"""


@dataclass(frozen=True)
class StaffActivity:
    when: str
    staff: str
    kind: str
    text: str

    @property
    def at(self) -> datetime:
        return datetime.strptime(self.when, "%d %b %Y, %I:%M %p")

    @property
    def remarks(self) -> str:
        """Text after ' · ' (v3 shows remarks that way)."""
        return self.text.split(" · ", 1)[1] if " · " in self.text else ""


class StaffActivityPage(StudentActivityPage):
    HEADING = "xpath=//main//h1[normalize-space()='Staff Activities']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Staff Activities']/following-sibling::p[1]"
    EXPECTED_COLUMNS = ["WHEN", "STAFF", "ACTIVITY"]
    EMPTY_TEXT = "No staff activity on this account."
    NO_STAFF_LABEL = "Deleted account"  # what v3 shows today for system events

    def url(self, student_id: int | str, **params) -> str:
        return super().url(student_id, **params).replace("/activities", "/staff-activities", 1)

    def wait_until_loaded(self) -> "StaffActivityPage":
        def ready():
            if self.exists(self.LOAD_ERROR):
                return True
            content = self.exists(f"{self.ROWS} td:nth-child(3)") or self.exists(self.EMPTY)
            return content and not self.exists(self.LOADING)

        self.wait_until(ready, "Staff activities did not finish loading")
        return self

    def rows(self) -> list[StaffActivity]:
        return [] if self.is_empty() else [StaffActivity(**r) for r in self.js(_READ_ROWS_JS)]
