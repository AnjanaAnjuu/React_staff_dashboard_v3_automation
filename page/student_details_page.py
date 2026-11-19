"""Page objects for one student: /students/<id> and its four sub-pages.

Layout (Nov 2026):

* h1 "Student Details", tab links: Referrals, Attended exams,
  Student activities, Staff activities.
* Profile card: title "<name> | Unique ID EPS…", "Joined <date>", an Edit
  details button, and a <dl> of fields (Registered phone, Parent phone, …).
* Remarks and Tags sections (Update Remarks button).
* Premium Subscriptions table: SUBSCRIPTION, STATUS, DATES, PEOPLE, PAYMENT,
  REFUND AMOUNT, ACTIONS, with Standard (n) / Monthly (n) tabs.
* Trial subscriptions table: SUBSCRIPTION, STATUS, CREATED, ACTIONS.
* Exam registrations, then a "Danger zone" (Discontinue An Enrolment,
  Delete Student).

This page object only reads the page and follows links. It never clicks
Edit, Update Remarks, Add Enrolment, Add Exam Registration, Discontinue or
Delete.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_TABLES_JS = """
() => {
  const out = {};
  for (const card of document.querySelectorAll('main [data-slot=card]')) {
    const title = card.querySelector('[data-slot=card-title]');
    const table = card.querySelector('table');
    if (!title || !table) continue;
    const headers = [...table.querySelectorAll('thead th')].map(th => th.textContent.trim().toUpperCase());
    out[title.textContent.trim()] = {
      headers,
      rows: [...table.querySelectorAll('tbody tr')].filter(tr => tr.children.length > 1).map(tr => {
        const row = {};
        [...tr.children].forEach((td, i) => {
          const pairs = {};
          td.querySelectorAll('dl > div').forEach(div => {
            const dt = div.querySelector('dt'), dd = div.querySelector('dd');
            if (dt && dd) pairs[dt.textContent.trim()] = dd.textContent.trim();
          });
          row[headers[i] || i] = {text: td.innerText.trim(), pairs,
            badges: [...td.querySelectorAll('[data-slot=badge]')].map(b => b.textContent.trim())};
        });
        return row;
      }),
      empty: table.querySelector('tbody tr td[colspan]') ? table.querySelector('tbody').innerText.trim() : '',
    };
  }
  return out;
}
"""

_PREMIUM_CUT_OFF_JS = """
() => {
  const card = [...document.querySelectorAll('main [data-slot=card]')]
    .find(c => c.querySelector('[data-slot=card-title]')?.textContent.trim() === 'Premium Subscriptions');
  const t = card && card.querySelector('table');
  if (!t) return [];
  const box = (t.closest('[data-slot=table-container]') || t.parentElement).getBoundingClientRect();
  return [...t.tHead.rows[0].cells].filter(c => c.getBoundingClientRect().right > box.right + 1)
    .map(c => c.textContent.trim().toUpperCase());
}
"""

LIST_LOADING = "main [data-slot='list-loading']"


def rupees(text: str) -> int:
    """'₹29,500' -> 29500; '—' or '' -> 0."""
    digits = re.sub(r"[^\d-]", "", text or "")
    return int(digits) if digits not in ("", "-") else 0


def parse_day(text: str) -> date | None:
    """'31 Mar 2027' or '11 Nov 2026, 12:04 PM' -> date; '—' -> None."""
    text = (text or "").split(",")[0].strip()
    try:
        return datetime.strptime(text, "%d %b %Y").date()
    except ValueError:
        return None


@dataclass
class Subscription:
    name: str
    badges: list[str]
    status: str
    dates: dict[str, str] = field(default_factory=dict)
    people: dict[str, str] = field(default_factory=dict)
    payment: dict[str, str] = field(default_factory=dict)
    refund: str = ""

    @property
    def expiry(self) -> date | None:
        return parse_day(self.dates.get("Expiry", ""))

    @property
    def batch_expiry(self) -> date | None:
        return parse_day(self.dates.get("Batch expiry", ""))

    def amount(self, label: str) -> int:
        return rupees(self.payment.get(label, ""))


def _href(locator) -> str:
    """Absolute link address, like Selenium's get_attribute('href')."""
    return locator.evaluate("el => el.href")


class StudentDetailsPage(BasePage):
    PATH = "/students"

    HEADING = "xpath=//main//h1[normalize-space()='Student Details']"
    PROFILE_TITLE = "xpath=//main//*[@data-slot='card-title'][.//*[starts-with(normalize-space(),'Unique ID')]]"
    JOINED = "xpath=//main//*[@data-slot='card-description'][starts-with(normalize-space(),'Joined ')]"
    PROFILE_FIELDS = "xpath=(//main//dl)[1]/div"
    BREADCRUMB = "xpath=//main//a[normalize-space()='Students' and @href='/students']"
    LOAD_ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"
    NOT_FOUND = "xpath=//main//*[contains(translate(normalize-space(),'NOTFUD','notfud'),'not found')]"
    # Ready when it shows the student or an error for a bad ID.
    READY = ("xpath=//main//h1[normalize-space()='Student Details']"
             " | //main//*[normalize-space()=\"This page couldn't load\"]")
    REMARKS = "main section[aria-labelledby='remarks-heading']"
    TAGS = "main section[aria-labelledby='tags-heading']"
    SUBSCRIPTION_TABS = "main [role='tab']"

    TAB_LINKS = {
        "Referrals": "referrals",
        "Attended exams": "exams",
        "Student activities": "activities",
        "Staff activities": "staff-activities",
    }
    FIELD_LABELS = [
        "Registered phone", "Parent phone", "Date of birth", "Lead score", "Last active",
        "Default course", "Active batch", "Last OTP", "Address", "Pincode", "District",
    ]
    ACTION_BUTTONS = [
        "Edit details", "Update Remarks", "Add Enrolment", "Add Exam Registration",
        "Discontinue An Enrolment", "Delete Student",
    ]

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self, student_id: int | str) -> str:
        return f"{self.base_url}{self.PATH}/{student_id}"

    def open(self, student_id: int | str) -> "StudentDetailsPage":
        self.open_url(self.url(student_id))
        return self

    def wait_until_loaded(self) -> "StudentDetailsPage":
        self.wait_until(
            lambda: self.exists(self.PROFILE_FIELDS) or self.exists(self.LOAD_ERROR) or self.exists(self.NOT_FOUND),
            "Student details did not finish loading",
        )
        if self.exists(self.PROFILE_FIELDS):
            # Subscription tables load separately; wait until they settle.
            self.wait_until(lambda: not self.exists(LIST_LOADING))
        return self

    def has_loaded_student(self) -> bool:
        return self.exists(self.PROFILE_FIELDS)

    def shows_generic_error(self) -> bool:
        return self.exists(self.LOAD_ERROR)

    def shows_not_found(self) -> bool:
        return self.exists(self.NOT_FOUND)

    def student_id_in_url(self) -> str:
        return urlparse(self.current_url()).path.rstrip("/").rsplit("/", 1)[-1]

    # --------------------------------------------------------------- profile
    def name(self) -> str:
        spans = self.visible(self.PROFILE_TITLE).locator("xpath=./span")
        return spans.first.inner_text().strip() if spans.count() else ""

    def eps_id(self) -> str:
        m = re.search(r"EPS\d+", self.text_of(self.PROFILE_TITLE))
        return m.group(0) if m else ""

    def joined_text(self) -> str:
        return self.text_of(self.JOINED).removeprefix("Joined").strip()

    def joined_at(self) -> datetime:
        return datetime.strptime(self.joined_text(), "%d %b %Y, %I:%M %p")

    def _field_rows(self):
        rows = self.loc(self.PROFILE_FIELDS)
        return [rows.nth(i) for i in range(rows.count())]

    def fields(self) -> dict[str, str]:
        """{'Registered phone': '+91 98765 43210', 'Parent phone': '—', ...} in page order."""
        out = {}
        for row in self._field_rows():
            dt, dd = row.locator("dt"), row.locator("dd")
            if dt.count() and dd.count():
                out[dt.first.inner_text().strip()] = dd.first.inner_text().strip()
        return out

    def field(self, label: str) -> str:
        return self.fields().get(label, "")

    def field_link(self, label: str) -> str:
        for row in self._field_rows():
            dt = row.locator("dt")
            if dt.count() and dt.first.inner_text().strip() == label:
                links = row.locator("dd a")
                return _href(links.first) if links.count() else ""
        return ""

    def remarks_text(self) -> str:
        return self.visible(self.REMARKS).inner_text()

    def tags_text(self) -> str:
        return self.visible(self.TAGS).inner_text()

    def page_text(self) -> str:
        return self.visible("main").inner_text()

    # ------------------------------------------------------------ navigation
    def _tab(self, label: str):
        return self.loc(f"xpath=//main//a[normalize-space()={self.xpath_literal(label)}]").first

    def tab_link(self, label: str) -> str:
        return _href(self._tab(label))

    def open_tab(self, label: str) -> "StudentSubPage":
        self._tab(label).evaluate("el => el.click()")
        slug = self.TAB_LINKS[label]
        self.wait_until(lambda: urlparse(self.current_url()).path.rstrip("/").endswith("/" + slug))
        return StudentSubPage(self.page, self.base_url, self.timeout).wait_until_loaded()

    def back_to_students(self) -> str:
        self.visible(self.BREADCRUMB).evaluate("el => el.click()")
        self.wait_until(lambda: urlparse(self.current_url()).path.rstrip("/") == self.PATH)
        return self.current_url()

    # --------------------------------------------------------------- actions
    def visible_actions(self) -> list[str]:
        """Which of ACTION_BUTTONS are on the page (by text or aria-label). Never clicks."""
        found = []
        for label in self.ACTION_BUTTONS:
            q = self.xpath_literal(label)
            if self.exists(f"xpath=//main//button[normalize-space()={q} or @aria-label={q}]"):
                found.append(label)
        return found

    # --------------------------------------------------------- subscriptions
    def tables(self) -> dict:
        return self.js(_READ_TABLES_JS)

    def premium_headers(self) -> list[str]:
        return self.tables().get("Premium Subscriptions", {}).get("headers", [])

    def premium(self) -> list[Subscription]:
        table = self.tables().get("Premium Subscriptions", {"rows": []})
        subs = []
        for r in table["rows"]:
            sub_cell = r.get("SUBSCRIPTION", {})
            subs.append(Subscription(
                name=sub_cell.get("text", "").split("\n")[0],
                badges=sub_cell.get("badges", []),
                status=r.get("STATUS", {}).get("text", ""),
                dates=r.get("DATES", {}).get("pairs", {}),
                people=r.get("PEOPLE", {}).get("pairs", {}),
                payment=r.get("PAYMENT", {}).get("pairs", {}),
                refund=r.get("REFUND AMOUNT", {}).get("text", ""),
            ))
        return subs

    def trial_headers(self) -> list[str]:
        return self.tables().get("Trial subscriptions", {}).get("headers", [])

    def trials(self) -> list[dict[str, str]]:
        table = self.tables().get("Trial subscriptions", {"rows": []})
        return [
            {"name": r["SUBSCRIPTION"]["text"], "status": r["STATUS"]["text"], "created": r["CREATED"]["text"]}
            for r in table["rows"]
        ]

    def subscription_tab_counts(self) -> dict[str, int]:
        """{'Standard': 1, 'Monthly': 0} from the 'Standard (1)' / 'Monthly (0)' tabs."""
        counts = {}
        for text in self.loc(self.SUBSCRIPTION_TABS).all_inner_texts():
            m = re.match(r"(\w+) \((\d+)\)", text.strip())
            if m:
                counts[m.group(1)] = int(m.group(2))
        return counts

    def premium_total(self) -> int | None:
        """The 'N in total' number shown above Premium Subscriptions, if any."""
        m = re.search(r"Premium Subscriptions\s+(\d+) in total", self.page_text())
        return int(m.group(1)) if m else None

    def section_empty_message(self, title: str) -> str:
        """Text such as 'No premium subscriptions.' for an empty section."""
        card = self.loc(
            f"xpath=//main//*[@data-slot='card'][.//*[@data-slot='card-title'][normalize-space()={self.xpath_literal(title)}]]"
        )
        return card.first.inner_text() if card.count() else ""

    # ----------------------------------------------------------------- layout
    def premium_columns_cut_off(self) -> list[str]:
        return self.js(_PREMIUM_CUT_OFF_JS)

    def page_scrolls_sideways(self) -> bool:
        return self.js("() => document.documentElement.scrollWidth > window.innerWidth")


class StudentSubPage(BasePage):
    """Referrals, Attended exams, Student activities or Staff activities."""

    HEADING = "main h1"
    BACK = "xpath=//main//a[normalize-space()='Back']"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url

    def wait_until_loaded(self) -> "StudentSubPage":
        self.wait_until(lambda: self.exists(self.HEADING) and self.exists("main table"))
        self.wait_until(lambda: not self.exists(LIST_LOADING))
        return self

    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def back_href(self) -> str:
        return _href(self.visible(self.BACK))

    def headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc("main table thead th").all_inner_texts()]

    def page_text(self) -> str:
        return self.visible("main").inner_text()
