"""Page object for Add Enrolment on a student's page (/students/<id>).

The dialog has two tabs:

* Standard enrolment: Grade (optional), Course, Batch (only batches open for
  registration, shown as "<title> · ends <date>"), Subject wise, Payment type
  (Full payment / Partial payment / EMI), Course fee (read-only), Discount
  (+ Discount reason when > 0), First payment, Next payment (Partial),
  Instalments + Gap (EMI), Balance, Tag, Sales person (optional).
  Buttons: Cancel, Review -> review screen with Back, Confirm enrolment.
* Monthly subscription: Grade, Course, Batch, plan text and Discount plan.

Only ``confirm()`` creates an enrolment. Everything else fills the form,
opens the review screen or closes the dialog. A new enrolment is Pending
until its first payment is recorded.
"""

from __future__ import annotations

import re
import time

from playwright.sync_api import Page

from page.base_page import BasePage

_FIND_SELECT = """
  let sel = control.parentElement.querySelector('select');
  if (!sel) { let n = control.nextElementSibling; while (n && n.tagName !== 'SELECT') n = n.nextElementSibling; sel = n; }
"""

# Pick an option in the hidden <select> that mirrors a combobox.
_PICK_JS = """
(control, [text, exact]) => {
""" + _FIND_SELECT + """
  if (!sel) return null;
  const opt = [...sel.options].find(o => exact ? o.text.trim() === text : o.text.trim().startsWith(text));
  if (!opt) return null;
  Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(sel, opt.value);
  sel.dispatchEvent(new Event('change', {bubbles: true}));
  return opt.text.trim();
}
"""

_OPTIONS_JS = """
(control) => {
""" + _FIND_SELECT + """
  return sel ? [...sel.options].filter(o => o.value !== '').map(o => o.text.trim()) : [];
}
"""

_SET_INPUT_JS = """
(el, v) => {
  const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
  el.dispatchEvent(new Event('input', {bubbles: true}));
  el.dispatchEvent(new Event('change', {bubbles: true}));
  el.dispatchEvent(new FocusEvent('focusout', {bubbles: true}));
}
"""

SCHEDULE_HEADER = "PAYMENT\tDUE\tAMOUNT"


def rupees(text: str) -> int:
    """'₹9,999' -> 9999, '-₹1' -> -1, '—' -> 0."""
    sign = -1 if text.strip().startswith("-") else 1
    digits = re.sub(r"[^\d]", "", text or "")
    return sign * int(digits) if digits else 0


class AddEnrolmentPage(BasePage):
    """The Add Enrolment dialog on a student's detail page."""

    URL = "https://staff-dashboard-v3.pages.dev/students/720134"

    ADD_ENROLMENT = "xpath=//main//button[normalize-space()='Add Enrolment']"
    # The dialog is titled "Add Enrolment", then "Review" on the review screen.
    # (Until Nov 2026 it had "Standard enrolment" / "Monthly subscription" tabs.)
    DIALOG = "xpath=//*[@role='dialog'][.//h2[normalize-space()='Add Enrolment' or normalize-space()='Review']]"
    TAB_STANDARD = "xpath=//*[@role='dialog']//*[@role='tab'][normalize-space()='Standard enrolment']"
    TAB_MONTHLY = "xpath=//*[@role='dialog']//*[@role='tab'][normalize-space()='Monthly subscription']"
    REVIEW = "xpath=//*[@role='dialog']//button[normalize-space()='Review']"
    BACK = "xpath=//*[@role='dialog']//button[normalize-space()='Back']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    CONFIRM = "xpath=//*[@role='dialog']//button[normalize-space()='Confirm enrolment']"
    REVIEW_HEADING = "xpath=//*[@role='dialog']//*[normalize-space()='Check the details, then confirm.']"
    SUBJECT_WISE = "[role='dialog'] input[type='checkbox']"
    DISCOUNT_REASON = "[role='dialog'] textarea"
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error'], [role='dialog'] [role='alert']"
    TOAST = "[data-sonner-toast]"
    # Kept for older callers; the success message is a toast, not dialog text.
    SUCCESS_TITLE = "xpath=//*[@data-sonner-toast][contains(normalize-space(),'Enrolment added')]"

    COMBOBOXES = {
        "grade": "grade", "course": "course", "batch": "batch", "payment_type": "paymentType",
        "instalments": "emiDivisions", "gap": "emiGap", "tag": "tag", "sales_person": "salesPerson",
    }
    INPUTS = {
        "fee": "fee", "discount": "discount", "first_payment": "amount", "next_payment": "remainingPayment",
        "balance": "balance", "instalment_amount": "emiAmount",
    }

    def __init__(self, page: Page, timeout: int = 20, base_url: str | None = None) -> None:
        super().__init__(page, timeout)
        self.base_url = (base_url or "https://staff-dashboard-v3.pages.dev").rstrip("/")

    # ------------------------------------------------------------------ open
    def open(self, url: str | None = None) -> "AddEnrolmentPage":
        self.open_url(url or self.URL)
        return self

    def open_student(self, student_id: int | str) -> "AddEnrolmentPage":
        return self.open(f"{self.base_url}/students/{student_id}")

    def open_dialog(self) -> "AddEnrolmentPage":
        button = self.visible(self.ADD_ENROLMENT)
        self.scroll_center(button)
        button.click()
        self.visible(self.DIALOG)
        self.wait_until(lambda: self._control("course").is_visible(), "Course field did not appear")
        self.wait_until(lambda: len(self.options("course")) > 0, "No courses loaded")
        return self

    def is_open(self) -> bool:
        return self.exists(self.DIALOG)

    def cancel(self) -> None:
        self.loc(self.CANCEL).first.click()
        self.wait_until(lambda: not self.is_open(), "Cancel did not close the dialog")

    def close_with_escape(self) -> None:
        self.press_escape()
        self.wait_until(lambda: not self.is_open())

    def switch_to(self, tab: str) -> None:
        """'standard' or 'monthly'."""
        tab_el = self.loc(self.TAB_MONTHLY if tab == "monthly" else self.TAB_STANDARD).first
        tab_el.click()
        self.wait_until(lambda: tab_el.get_attribute("aria-selected") == "true")
        time.sleep(0.5)

    def active_tab(self) -> str:
        monthly = self.loc(self.TAB_MONTHLY)
        return "monthly" if monthly.count() and monthly.first.get_attribute("aria-selected") == "true" else "standard"

    # --------------------------------------------------------------- fields
    def _control(self, name: str):
        return self.loc(f"[id='{self.COMBOBOXES.get(name, name)}']").first

    def _input(self, name: str):
        return self.loc(f"[id='{self.INPUTS.get(name, name)}']").first

    def has_field(self, name: str) -> bool:
        field_id = self.COMBOBOXES.get(name) or self.INPUTS.get(name) or name
        return self.any_visible(f"[id='{field_id}']")

    def options(self, name: str) -> list[str]:
        return self._control(name).evaluate(_OPTIONS_JS)

    def value(self, name: str) -> str:
        if name in self.COMBOBOXES:
            return self._control(name).inner_text().strip()
        return self._input(name).input_value()

    def is_read_only(self, name: str) -> bool:
        return self._input(name).get_attribute("readonly") is not None

    def select(self, control_id: str, option_text: str | None = None) -> str:
        """Choose an option (by its start text); the first one when no text is given."""
        name = next((k for k, v in self.COMBOBOXES.items() if v == control_id), control_id)
        if option_text is None:
            opts = self.options(name)
            if not opts:
                raise AssertionError(f"No options for {control_id}")
            option_text = opts[0]
        chosen = self._control(name).evaluate(_PICK_JS, [option_text, False])
        if not chosen:
            raise AssertionError(f"No option starting {option_text!r} for {control_id}: {self.options(name)[:10]}")
        time.sleep(0.4)
        return chosen

    def wait_for_options(self, name: str, starting: str | None = None) -> list[str]:
        def ready():
            opts = self.options(name)
            if starting:
                return opts if any(o.startswith(starting) for o in opts) else False
            return opts or False

        return self.wait_until(ready, f"{name} options did not load")

    def choose_course(self, grade: str | None = None, course: str | None = None,
                      batch: str | None = None) -> dict[str, str]:
        """Pick grade (optional), course and batch. Returns what was chosen."""
        chosen_grade = self.select("grade", grade) if grade else self.value("grade")
        self.wait_for_options("course", course)
        chosen_course = self.select("course", course)
        self.wait_for_options("batch", batch)
        chosen_batch = self.select("batch", batch)
        self.wait_until(lambda: self.active_tab() == "monthly" or rupees(self.value("fee")) >= 0)
        time.sleep(0.8)
        return {"grade": chosen_grade, "course": chosen_course, "batch": chosen_batch}

    def set_payment_type(self, kind: str) -> None:
        """'Full payment', 'Partial payment' or 'EMI'."""
        self.select("paymentType", kind)

    def set_discount(self, amount: str | int) -> None:
        self.type_into("discount", str(amount))

    def set_discount_reason(self, text: str) -> None:
        self.loc(self.DISCOUNT_REASON).first.evaluate(_SET_INPUT_JS, text)

    def has_discount_reason(self) -> bool:
        return self.any_visible(self.DISCOUNT_REASON)

    def type_into(self, name: str, value: str) -> None:
        self._input(name).evaluate(_SET_INPUT_JS, value)
        time.sleep(0.3)

    def set_instalments(self, count: int, gap_months: int = 1) -> None:
        self.select("emiDivisions", f"{count} instalment")
        self.select("emiGap", f"{gap_months} month")

    def _dialog_text(self) -> str:
        return self.loc(self.DIALOG).first.inner_text()

    def subject_wise(self, on: bool = True) -> list[tuple[str, int]]:
        """Tick Subject wise and return [(subject, price)]."""
        box = self.loc(self.SUBJECT_WISE).first
        if box.is_checked() != on:
            box.click()
            time.sleep(0.8)
        if not on:
            return []
        part = self._dialog_text().split("Subject wise", 1)[1].split("Fee and payment", 1)[0]
        pairs = re.findall(r"([^\n₹]+?)\n(₹[\d,]+)", part)
        return [(name.strip(), rupees(price)) for name, price in pairs]

    def monthly_plan_text(self) -> str:
        m = re.search(r"₹[\d,]+ a month[^\n]*", self._dialog_text())
        return m.group(0) if m else ""

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    # ---------------------------------------------------------------- review
    def review_enabled(self) -> bool:
        return self.loc(self.REVIEW).first.is_enabled()

    def review(self) -> None:
        self.click(self.REVIEW)
        self.visible(self.CONFIRM)

    def try_review(self) -> list[str]:
        """Press Review. Returns [] if the review screen opened, else the errors."""
        self.click(self.REVIEW)
        self.try_wait(lambda: self.exists(self.CONFIRM) or self.errors(), self.timeout)
        return [] if self.is_review_displayed(wait=False) else self.errors()

    def is_review_displayed(self, wait: bool = True) -> bool:
        if not wait:
            return self.any_visible(self.CONFIRM)
        return bool(self.try_wait(lambda: self.any_visible(self.CONFIRM), self.timeout))

    def back(self) -> None:
        self.loc(self.BACK).first.click()
        self.wait_until(lambda: self.exists(self.REVIEW))

    def review_summary(self) -> dict[str, str]:
        """{'Student': 'Student Name (EPS772079)', 'Course fee': '₹9,999', ...} from the review screen."""
        body = self._dialog_text().split("Check the details, then confirm.", 1)[-1].split(SCHEDULE_HEADER, 1)[0]
        labels = ["Student", "Course", "Batch", "Course fee", "Discount", "Payable", "Payment type",
                  "First payment", "Next payment", "Balance", "Instalments", "Tag", "Sales person"]
        out = {}
        lines = [x.strip() for x in body.split("\n") if x.strip()]
        for i, line in enumerate(lines[:-1]):
            if line in labels and line not in out:
                out[line] = lines[i + 1]
        return out

    def review_schedule(self) -> list[tuple[str, str, int]]:
        """[('First payment', 'Today', 3001), ('Instalment 1', '13 Dec 2026', 3499), ...]."""
        text = self._dialog_text()
        if SCHEDULE_HEADER not in text:
            return []
        rows = []
        for line in text.split(SCHEDULE_HEADER, 1)[1].split("\n"):
            parts = line.split("\t")
            if len(parts) == 3 and "₹" in parts[2]:
                rows.append((parts[0].strip(), parts[1].strip(), rupees(parts[2])))
        return rows

    # --------------------------------------------------------------- confirm
    def confirm(self) -> str:
        """CREATES AN ENROLMENT. Press Confirm enrolment and return the toast text."""
        self.click(self.CONFIRM)
        toast = self.wait_until(
            lambda: next(iter(self.texts(self.TOAST, visible_only=False)), False) or (not self.is_open() and " "),
            "Confirm showed nothing",
        )
        return toast.strip()

    def success_message(self) -> str:
        return self.text_of(self.SUCCESS_TITLE)

    def _control_text(self, control_id: str) -> str:
        return self.loc(f"[id='{control_id}']").first.inner_text().strip()

    @staticmethod
    def _xpath_literal(value: str) -> str:
        return BasePage.xpath_literal(value)
