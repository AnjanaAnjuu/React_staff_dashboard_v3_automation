"""Page object for Add student: the dialog opened from /students.

Fields: Name, Phone number (+91), Parent's phone number (+91).
Buttons: Cancel, Add student. The dialog is in the URL as ``?add=true``.

Only ``create()`` adds a student. ``submit_with_empty_name()`` refuses to run
unless the Name is empty, so the form is always rejected and nothing is saved.
"""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage

_PASTE_JS = """
([el, value]) => {
  el.focus();
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  setter.call(el, value);
  el.dispatchEvent(new Event('input', {bubbles: true}));
  el.dispatchEvent(new FocusEvent('focusout', {bubbles: true}));
}
"""


class AddStudentPage(BasePage):
    """The Add student dialog on /students (URL: /students?add=true)."""

    PATH = "/students"
    ADD_BUTTON = "xpath=//main//button[normalize-space()='Add student']"
    SEARCH = "main input[type='search']"
    DIALOG = "[role='dialog']"
    OPEN_MARKER = "[role='dialog'] #phone"
    SUBMIT = "[role='dialog'] button[type='submit']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    TOAST = "[data-sonner-toast]"
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error'], [role='dialog'] [role='alert']"
    FIELDS = {"name": "name", "phone": "phone", "parent_phone": "parentPhone"}

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ open
    def open_from_list(self) -> "AddStudentPage":
        """Open /students and click the Add student button."""
        self.open_url(f"{self.base_url}{self.PATH}")
        return self.click_add_button()

    def click_add_button(self) -> "AddStudentPage":
        button = self.visible(self.ADD_BUTTON)
        self.scroll_center(button)
        button.click()
        return self.wait_until_open()

    def open_by_url(self) -> "AddStudentPage":
        """Open /students?add=true, which opens the dialog directly."""
        self.open_url(f"{self.base_url}{self.PATH}?add=true")
        return self.wait_until_open()

    def query_params(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.page.url).query).items()}

    def wait_until_open(self) -> "AddStudentPage":
        self.wait_until(lambda: self.exists(self.OPEN_MARKER), "The Add student dialog did not open")
        return self

    def is_open(self) -> bool:
        return self.exists(self.OPEN_MARKER)

    # ---------------------------------------------------------------- fields
    def _field(self, name: str):
        return self.loc(f"[role='dialog'] #{self.FIELDS[name]}").first

    def type(self, name: str, value: str) -> None:  # noqa: A003 - mirrors BasePage.type
        field = self._field(name)
        field.click()
        field.fill("")
        if value:
            field.press_sequentially(value)
        field.press("Tab")

    def paste(self, name: str, value: str) -> None:
        """Put text in a field as a paste would (all at once)."""
        self._field(name).evaluate(_PASTE_JS.replace("([el, value])", "(el, value)"), value)

    def value(self, name: str) -> str:
        return self._field(name).input_value()

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    def invalid_fields(self) -> list[str]:
        return [key for key in self.FIELDS if self._field(key).get_attribute("aria-invalid") == "true"]

    # --------------------------------------------------------------- actions
    def submit_with_empty_name(self) -> list[str]:
        """Click Add student, but only while Name is empty, so nothing is created."""
        if self.value("name").strip():
            raise AssertionError("Refusing to submit Add student with a name: it could create a student")
        self.loc(self.SUBMIT).first.click()
        self.wait_until(self.errors, "Add student showed no errors")
        return self.errors()

    def create(self, name: str, phone: str, parent_phone: str) -> dict:
        """CREATES A STUDENT. Fill the form, click Add student and report what happened.

        Returns {'closed', 'errors', 'toasts', 'url'}: closed is True when the
        dialog went away (the student was added), errors lists field or server
        errors shown in the dialog.
        """
        self.type("name", name)
        self.type("phone", phone)
        self.type("parent_phone", parent_phone)
        self.loc(self.SUBMIT).first.click()
        self.wait_until(lambda: not self.is_open() or self.errors(),
                        "Add student neither closed nor showed an error")
        return {
            "closed": not self.is_open(),
            "errors": [] if not self.is_open() else self.errors(),
            "toasts": self.texts(self.TOAST, visible_only=False),
            "url": self.page.url,
        }

    def cancel(self) -> None:
        self.loc(self.CANCEL).first.click()
        self.wait_until(lambda: not self.is_open())
