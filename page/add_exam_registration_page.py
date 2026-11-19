"""Page object for Add Exam Registration on a student's page (/students/<id>).

The dialog has:
* Exam * : a select (shown as a combobox) with 13 exams.
* Registration Number * : a text box.
* Cancel, Save and a Close (X) button.

The "Exam registrations" card lists saved registrations, or says
"No exam registrations." when there are none.

Only ``save()`` can add a registration. ``submit_without_exam()`` refuses to
run unless no exam is chosen, so the form is always rejected.
"""

from __future__ import annotations

from playwright.sync_api import Page

from page.base_page import BasePage


class AddExamRegistrationPage(BasePage):
    OPEN_BUTTON = "xpath=//main//button[normalize-space()='Add Exam Registration']"
    DIALOG = "xpath=//*[@role='dialog'][.//*[normalize-space()='Add Exam Registration']]"
    EXAM = "#exam-registration-exam"
    EXAM_SELECT = "[role='dialog'] select"
    NUMBER = "#exam-registration-number"
    SAVE = "xpath=//*[@role='dialog']//button[@type='submit']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    CLOSE = "xpath=//*[@role='dialog']//button[@aria-label='Close' or normalize-space()='Close']"
    OPTION = "[role='option']"
    TOAST = "[data-sonner-toast]"
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error'], [role='dialog'] [role='alert']"
    EXAM_CARD = "xpath=//main//*[@data-slot='card'][.//*[@data-slot='card-title'][normalize-space()='Exam registrations']]"

    PLACEHOLDER = "Select Exam"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------ open/close
    def open_dialog(self) -> "AddExamRegistrationPage":
        button = self.visible(self.OPEN_BUTTON)
        self.scroll_center(button)
        button.click()
        self.wait_until(lambda: self.exists(self.NUMBER), "Add Exam Registration did not open")
        return self

    def is_open(self) -> bool:
        return self.exists(self.NUMBER)

    def _close_with(self, action) -> None:
        action()
        self.wait_until(lambda: not self.is_open(), "Add Exam Registration did not close")

    def cancel(self) -> None:
        self._close_with(lambda: self.loc(self.CANCEL).first.click())

    def close_with_x(self) -> None:
        self._close_with(lambda: self.visible_items(self.CLOSE)[-1].click())

    def close_with_escape(self) -> None:
        self._close_with(self.press_escape)

    # ---------------------------------------------------------------- fields
    def exam_label(self) -> str:
        return self.loc(self.EXAM).first.inner_text().strip()

    def exam_options(self) -> list[str]:
        """Exam names in the order shown (the hidden select mirrors the list)."""
        return self.loc(self.EXAM_SELECT).first.evaluate(
            "s => [...s.options].filter(o => o.value).map(o => o.textContent.trim())"
        )

    def choose_exam(self, name: str) -> None:
        """Pick an exam from the visible list."""
        self.loc(self.EXAM).first.click()
        options = self.loc(self.OPTION)
        option = self.wait_until(
            lambda: next((options.nth(i) for i in range(options.count())
                          if options.nth(i).inner_text().strip() == name), False),
            f"No exam option {name!r}",
        )
        option.scroll_into_view_if_needed()
        option.click()
        self.wait_until(lambda: self.exam_label() == name, f"Exam {name!r} was not selected")

    def type_number(self, value: str) -> None:
        field = self.loc(self.NUMBER).first
        field.click()
        field.fill("")
        if value:
            field.press_sequentially(value)

    def number_value(self) -> str:
        return self.loc(self.NUMBER).first.input_value()

    def is_required(self, selector: str) -> bool:
        el = self.loc(selector).first
        return el.get_attribute("aria-required") == "true" or el.get_attribute("required") is not None

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    def invalid_fields(self) -> list[str]:
        out = []
        if self.loc(self.EXAM).first.get_attribute("aria-invalid") == "true":
            out.append("exam")
        if self.loc(self.NUMBER).first.get_attribute("aria-invalid") == "true":
            out.append("number")
        return out

    # ---------------------------------------------------------------- submit
    def submit_without_exam(self) -> list[str]:
        """Press Save while no exam is chosen, so nothing can be saved."""
        if self.exam_label() != self.PLACEHOLDER:
            raise AssertionError("Refusing to press Save with an exam chosen: it could add a registration")
        self.loc(self.SAVE).first.click()
        self.wait_until(self.errors, "Save showed no errors")
        return self.errors()

    def save(self, exam: str, number: str) -> dict:
        """ADDS A REGISTRATION. Fill the form, press Save and report what happened."""
        self.choose_exam(exam)
        self.type_number(number)
        self.loc(self.SAVE).first.click()
        self.wait_until(lambda: not self.is_open() or self.errors(), "Save neither closed nor showed an error")
        return {
            "closed": not self.is_open(),
            "errors": self.errors() if self.is_open() else [],
            "toasts": self.texts(self.TOAST, visible_only=False),
        }

    # ----------------------------------------------------------- saved list
    def registrations_text(self) -> str:
        return self.visible(self.EXAM_CARD).inner_text()

    def has_no_registrations(self) -> bool:
        return "No exam registrations" in self.registrations_text()

    def registration_rows(self) -> list[str]:
        card = self.visible(self.EXAM_CARD)
        return [t.strip() for t in card.locator("tbody tr").all_inner_texts() if t.strip()]
