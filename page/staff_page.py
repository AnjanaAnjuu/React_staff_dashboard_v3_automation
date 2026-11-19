"""Page objects for Staff: the list at /staff and the Add staff dialog.

v3 (/staff), Nov 2026:
* "All active staff accounts." Table: ID, CREATED, NAME, EMP ID, USERNAME,
  JOINED ON, ROLE, ACTIONS (Edit, Telegram, Log in as). Newest first.
  Every column except ID and ACTIONS sorts; URL ?sort=<col>&dir=asc.
* Search box #staff-search ("Name, username, EMP ID or ID"), URL ?q=.
* "Filter by role": a multi-select menu of the roles that have staff,
  URL ?roles=<id>,<id>. Live text "Showing 1–50 of 1,442" or
  "Showing 1–16 of 16 matching filters"; "No staff match these filters.".
* All staff are loaded in one request; search, filter and sort run in the
  browser.
* Add staff (URL ?add=true): Name, Username, Phone number, EMP ID,
  Joined (optional, date picker), Role, Password (with Show password,
  "At least 8 characters."), Extra permission groups (after a role is chosen).
  Buttons Cancel, Add staff, Close.

Old dashboard (/staff-dashboard/staff/manager/): table #, Created, Name
("Name (EMP ID)"), EMP ID, Joined Date, oldest first, one "Search:" box that
also matches the role; Add Staff modal with Name, Username, Phone, EMP ID,
Joined Date, Password (plain text), User type, Groups (all 22 shown).

Only ``AddStaffDialog.create()`` changes data.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlencode, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_READ_ROWS_JS = """
() => {
  const headers = [...document.querySelectorAll('main table thead th')].map(th => th.innerText.trim().toUpperCase());
  return [...document.querySelectorAll('main table tbody tr')]
    .filter(tr => tr.children.length >= headers.length - 1 && tr.children.length > 3)
    .map(tr => {
      const row = {};
      [...tr.children].forEach((td, i) => { row[headers[i] || i] = td.innerText.trim(); });
      row.__actions = [...tr.querySelectorAll('button[aria-label]')].map(b => b.getAttribute('aria-label'));
      return row;
    });
}
"""

# Roles offered in the Add staff form (same order as the form).
FORM_ROLES = [
    "No special access", "Course Manager", "Student Manager", "Analyst", "Finance", "Payment Team",
    "Admission Manager", "Sales Admin", "Course Coordinator", "Sales Team", "Mentor", "Mentor Admin",
    "Payment Admin", "CRM Manager", "Special User", "Teacher",
]


def to_int(text: str) -> int:
    return int(text.replace(",", ""))


class StaffPage(BasePage):
    PATH = "/staff"

    HEADING = "xpath=//main//h1[normalize-space()='Staff']"
    SEARCH = "#staff-search"
    ROLE_FILTER = "main button[aria-label='Filter by role']"
    ROLE_ITEMS = "[data-radix-popper-content-wrapper] [role='menuitemcheckbox']"
    LIVE = "main [aria-live]"
    HEADERS = "main table thead th"
    ROW = "main table tbody tr"
    EMPTY = "xpath=//main//tbody//*[starts-with(normalize-space(),'No staff')]"
    LOADING = "main [data-slot='list-loading']"
    ADD_BUTTON = "xpath=//main//button[normalize-space()='Add staff']"

    EXPECTED_COLUMNS = ["ID", "CREATED", "NAME", "EMP ID", "USERNAME", "JOINED ON", "ROLE", "ACTIONS"]
    SORTABLE = ["CREATED", "NAME", "EMP ID", "USERNAME", "JOINED ON", "ROLE"]
    SORT_PARAM = {"CREATED": None, "NAME": "name", "EMP ID": "empId", "USERNAME": "username",
                  "JOINED ON": "joined", "ROLE": "role"}

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self, **params) -> str:
        query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, **params) -> "StaffPage":
        self.open_url(self.url(**params))
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "StaffPage":
        self.wait_until(
            lambda: (self.exists(f"{self.ROW} td:nth-child(3)") or self.exists(self.EMPTY))
            and not self.exists(self.LOADING) and self.live_text(),
            "Staff list did not finish loading",
        )
        return self

    # --------------------------------------------------------------- reading
    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.current_url()).query).items()}

    def live_text(self) -> str:
        return " / ".join(self.texts(self.LIVE))

    def total(self) -> int:
        """Number of staff the list says it has (after search/filter)."""
        text = self.live_text()
        m = re.search(r"of ([\d,]+)", text)
        if m:
            return to_int(m.group(1))
        return 0 if "No staff" in text else len(self.rows())

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.HEADERS).all_inner_texts()]

    def sortable_columns(self) -> list[str]:
        headers = self.loc(self.HEADERS)
        return [headers.nth(i).inner_text().strip().upper() for i in range(headers.count())
                if headers.nth(i).locator("button").count()]

    def sort_state(self) -> dict[str, str]:
        headers = self.loc(self.HEADERS)
        state = {}
        for i in range(headers.count()):
            sort = headers.nth(i).get_attribute("aria-sort")
            if sort in ("ascending", "descending"):
                state[headers.nth(i).inner_text().strip().upper()] = sort
        return state

    def rows(self) -> list[dict]:
        """[{'ID': '776169', 'NAME': 'Anjana', 'EMP ID': 'EP7643', ..., '__actions': [...]}]"""
        return [] if self.is_empty() else self.js(_READ_ROWS_JS)

    def column(self, name: str) -> list[str]:
        return [r.get(name, "") for r in self.rows()]

    def is_empty(self) -> bool:
        return self.exists(self.EMPTY)

    def empty_message(self) -> str:
        found = self.loc(self.EMPTY)
        return found.first.inner_text().strip() if found.count() else ""

    def search_value(self) -> str:
        return self.visible(self.SEARCH).input_value()

    # --------------------------------------------------------------- actions
    def _after(self, action) -> "StaffPage":
        before = (self.current_url(), self.live_text())
        action()
        self.try_wait(lambda: (self.current_url(), self.live_text()) != before, self.timeout)
        return self.wait_until_loaded()

    def search(self, text: str) -> "StaffPage":
        box = self.visible(self.SEARCH)

        def type_it():
            box.fill("")
            if text:
                box.press_sequentially(text)

        self._after(type_it)
        try:
            self.wait_until(lambda: self.query_params().get("q", "").strip() == text.strip(), timeout=10)
        except Exception:
            raise AssertionError(f"Search {text!r} never reached the URL: url={self.page.url} "
                                 f"box={self.search_value()!r} live={self.live_text()!r}") from None
        return self.wait_until_loaded()

    def role_options(self) -> list[str]:
        self.visible(self.ROLE_FILTER).click()
        options = self.wait_until(lambda: [t.strip() for t in self.loc(self.ROLE_ITEMS).all_inner_texts()] or False)
        self.press_escape()
        self.wait_until(lambda: not self.any_visible(self.ROLE_ITEMS))
        return options

    def role_filter_label(self) -> str:
        return self.text_of(self.ROLE_FILTER)

    def toggle_roles(self, *names: str) -> "StaffPage":
        """Tick (or untick) roles in the role filter, then close the menu."""
        self.visible(self.ROLE_FILTER).click()
        self.wait_until(lambda: self.any_visible(self.ROLE_ITEMS), "Role menu did not open")
        for name in names:
            item = self.loc(self.ROLE_ITEMS).filter(has_text=re.compile(rf"^\s*{re.escape(name)}\s*$")).first
            self._after(item.click)
            if not self.any_visible(self.ROLE_ITEMS):  # menu closed after a pick
                self.visible(self.ROLE_FILTER).click()
        if self.any_visible(self.ROLE_ITEMS):
            self.press_escape()
        return self.wait_until_loaded()

    def sort_by(self, column: str) -> "StaffPage":
        headers = self.loc(self.HEADERS)
        index = next(i for i in range(headers.count()) if headers.nth(i).inner_text().strip().upper() == column.upper())
        return self._after(lambda: headers.nth(index).locator("button").first.click())

    def open_add_dialog(self) -> "AddStaffDialog":
        button = self.visible(self.ADD_BUTTON)
        self.scroll_center(button)
        button.click()
        return AddStaffDialog(self.page, self.base_url, self.timeout).wait_until_open()


class AddStaffDialog(BasePage):
    DIALOG = "xpath=//*[@role='dialog'][.//h2[normalize-space()='Add staff']]"
    TITLE = "[role='dialog'] h2"
    DESCRIPTION = "[role='dialog'] [data-slot='dialog-description']"
    FIELDS = {"name": "name", "username": "username", "phone": "phone", "emp_id": "empId", "password": "password"}
    ROLE = "[role='dialog'] #role"
    OPTION = "[role='option']"
    SUBMIT = "[role='dialog'] button[type='submit']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    SHOW_PASSWORD = "xpath=//*[@role='dialog']//button[@aria-label='Show password' or normalize-space()='Show password']"
    GROUPS_HINT = "Choose a role to see its extra permission groups."
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error']"
    TOAST = "[data-sonner-toast]"

    EMPTY_FORM_ERRORS = [
        "Enter the staff member's name",
        "Enter a username (usually their email address)",
        "Enter the phone number",
        "Enter the EMP ID",
        "Choose a role",
        "Use at least 8 characters",
    ]

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------ open/close
    def wait_until_open(self) -> "AddStaffDialog":
        self.wait_until(self.is_open, "Add staff dialog did not open")
        return self

    def is_open(self) -> bool:
        return self.any_visible("[role='dialog'] #name")

    def cancel(self) -> None:
        self.loc(self.CANCEL).first.click()
        self.wait_until(lambda: not self.is_open())

    def close_with_escape(self) -> None:
        self.press_escape()
        self.wait_until(lambda: not self.is_open())

    # --------------------------------------------------------------- reading
    def title(self) -> str:
        return self.text_of(self.TITLE)

    def description(self) -> str:
        return self.text_of(self.DESCRIPTION)

    def text(self) -> str:
        return self.loc("[role='dialog']").last.inner_text()

    def _field(self, name: str):
        return self.loc(f"[role='dialog'] #{self.FIELDS[name]}").first

    def labels(self) -> list[str]:
        return [t.strip() for t in self.loc("[role='dialog'] label").all_inner_texts() if t.strip()]

    def value(self, name: str) -> str:
        return self._field(name).input_value()

    def input_type(self, name: str) -> str:
        return self._field(name).get_attribute("type") or ""

    def max_length(self, name: str) -> int | None:
        value = self._field(name).evaluate("el => el.maxLength")
        return value if value and value > 0 else None

    def role_label(self) -> str:
        return self.text_of(self.ROLE)

    def role_options(self) -> list[str]:
        """Roles in the hidden <select> that mirrors the Role combobox."""
        return self.loc(self.ROLE).locator("xpath=following::select[1]").evaluate(
            "s => [...s.options].filter(o => o.value !== '').map(o => o.textContent.trim())"
        )

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    def error_for(self, name: str) -> str:
        """Error text under one field, '' if none."""
        selector = self.ROLE if name == "role" else f"[role='dialog'] #{self.FIELDS[name]}"
        field = self.loc(selector).first.locator("xpath=ancestor::*[@data-slot='field'][1]")
        if not field.count():
            return ""
        errors = field.locator("[data-slot='field-error']")
        return errors.first.inner_text().strip() if errors.count() else ""

    def invalid_fields(self) -> list[str]:
        out = [k for k in self.FIELDS if self._field(k).get_attribute("aria-invalid") == "true"]
        if self.loc(self.ROLE).first.get_attribute("aria-invalid") == "true":
            out.append("role")
        return out

    def focused_field(self) -> str:
        return self.js("() => document.activeElement && document.activeElement.id || ''")

    # --------------------------------------------------------------- typing
    def type(self, name: str, value: str) -> None:  # noqa: A003 - mirrors BasePage.type
        field = self._field(name)
        field.fill("")
        if value:
            field.press_sequentially(value)
        field.press("Tab")

    def choose_role(self, role: str) -> None:
        self.loc(self.ROLE).first.click()
        option = self.loc(self.OPTION).filter(has_text=re.compile(rf"^\s*{re.escape(role)}\s*$")).first
        option.wait_for(state="visible")
        option.scroll_into_view_if_needed()
        option.click()
        self.wait_until(lambda: self.role_label() == role, f"Role {role!r} was not chosen")

    def toggle_show_password(self) -> None:
        self.loc(self.SHOW_PASSWORD).first.click()

    # --------------------------------------------------------------- submit
    def submit_without_name(self) -> list[str]:
        """Press Add staff while Name is empty, so nothing can be created."""
        if self.value("name").strip():
            raise AssertionError("Refusing to submit Add staff with a name: it could create a staff login")
        self.loc(self.SUBMIT).first.click()
        self.wait_until(self.errors, "Add staff showed no errors")
        return self.errors()

    def create(self, name: str, username: str, phone: str, emp_id: str, role: str, password: str) -> dict:
        """CREATES A STAFF LOGIN. Fill the form, press Add staff, report what happened."""
        self.type("name", name)
        self.type("username", username)
        self.type("phone", phone)
        self.type("emp_id", emp_id)
        self.choose_role(role)
        self.type("password", password)
        self.loc(self.SUBMIT).first.click()
        self.wait_until(lambda: not self.is_open() or self.errors() or self.texts(self.TOAST, visible_only=False),
                        "Add staff neither closed nor showed an error")
        self.try_wait(lambda: not self.is_open(), 3)
        return {"closed": not self.is_open(), "errors": self.errors() if self.is_open() else [],
                "toasts": self.texts(self.TOAST, visible_only=False)}
