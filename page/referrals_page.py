"""Page object for a student's Referrals: /students/<id>/referrals.

v3 (Nov 2026): h1 "Referrals", "Students who joined with EPS<id>'s
referral.", Back link to /students/<id>, table JOINED, UNIQUE ID, NAME,
PHONE, DETAILS, 50 rows per page (URL ?page=&pageSize=). A student who hasn't
referred anyone: "This student hasn't referred anyone yet.".

Old dashboard (/staff-dashboard/user/referrals/<id>/): a DataTable #, Joined,
User, Phone, Action with "Show N entries" and "Search:".

Shares paging with AttendedExamPage. Read-only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from page.attended_exam_page import AttendedExamPage

_READ_ROWS_JS = """
() => [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.querySelector('a[href^="/students/"]'))
  .map(tr => {
    const c = [...tr.children].map(td => td.innerText.trim());
    const link = tr.querySelector('a[href^="/students/"]');
    return {joined: c[0], eps_id: c[1], name: c[2], phone: c[3],
            href: link.getAttribute('href'), details_label: link.getAttribute('aria-label') || ''};
  })
"""


@dataclass(frozen=True)
class Referral:
    joined: str
    eps_id: str
    name: str
    phone: str
    href: str
    details_label: str

    @property
    def joined_at(self) -> datetime:
        return datetime.strptime(self.joined, "%d %b %Y, %I:%M %p")

    @property
    def student_id(self) -> str:
        return self.href.rstrip("/").rsplit("/", 1)[-1]


class ReferralsPage(AttendedExamPage):
    HEADING = "xpath=//main//h1[normalize-space()='Referrals']"
    DESCRIPTION = "xpath=//main//h1[normalize-space()='Referrals']/following-sibling::p[1]"
    EMPTY = "xpath=//main//tbody//*[contains(normalize-space(),\"hasn't referred anyone\")]"
    DETAILS_LINKS = "main table tbody a[href^='/students/']"

    EXPECTED_COLUMNS = ["JOINED", "UNIQUE ID", "NAME", "PHONE", "DETAILS"]
    EMPTY_TEXT = "This student hasn't referred anyone yet."

    def url(self, student_id: int | str, **params) -> str:
        return super().url(student_id, **params).replace("/exams", "/referrals", 1)

    def wait_until_loaded(self) -> "ReferralsPage":
        def ready():
            if self.exists(self.LOAD_ERROR):
                return True
            content = self.exists(self.DETAILS_LINKS) or self.exists(self.EMPTY)
            return content and not self.exists(self.LOADING)

        self.wait_until(ready, "Referrals did not finish loading")
        return self

    def rows(self) -> list[Referral]:
        return [] if self.is_empty() else [Referral(**r) for r in self.js(_READ_ROWS_JS)]
