"""Page object for one refund request: /finance/refund-requests/<id>.

Layout of the page (Nov 2026):

* Header: "Refund Request Details", "#<id> · <student> · <course>", status badge.
* Cards: Student Details, Course Details, Amount Details, Additional Information.
* Follow-up card: contacted-parent and discontinue radios, "Remarks so far",
  reason checkboxes, remarks textarea, "Save remarks" (only on Pending).
* Bank details card: only for Offline refunds.
* Action buttons that change with the status, e.g. Pending shows
  Follow-Up / To Process / Fund Transferred / Cancel Refund, and To Process
  shows Cancel To Process / Process Refund / Cancel Refund. Plus a Close link.

Methods that only read or type never submit anything. Methods that change
data on the server are named ``save_*`` / ``click_action``.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from playwright.sync_api import Page

from page.base_page import BasePage


def _card(title: str) -> str:
    """XPath of a card's content block, found by its <h2> title."""
    return f"//main//div[@data-slot='card-content'][h2[normalize-space()='{title}']]"


def _titled_card(title: str) -> str:
    """XPath of a card found by its card-title (Follow-up, Bank details)."""
    return f"//main//div[@data-slot='card'][.//*[@data-slot='card-title'][normalize-space()='{title}']]"


def rupees(text: str) -> int:
    """'₹23,600' -> 23600."""
    digits = re.sub(r"[^\d-]", "", text)
    if not digits:
        raise ValueError(f"No amount in {text!r}")
    return int(digits)


class RefundDetailsPage(BasePage):
    PATH = "/finance/refund-requests"

    # Header
    HEADING = "xpath=//main//h1[normalize-space()='Refund Request Details']"
    SUBTITLE = "xpath=//main//header//h1/following-sibling::p[1]"
    STATUS_BADGE = "xpath=//main//header//*[@data-slot='badge']"
    BACK_LINK = "xpath=//main//header//a[normalize-space()='Refund Requests']"
    LOAD_ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"

    # Student Details
    STUDENT_NAME = "xpath=" + _card("Student Details") + "/p[1]"
    EPS_LINK = "xpath=" + _card("Student Details") + "/p[starts-with(normalize-space(),'EPS ID')]/a"
    ENROLMENT_LINK = "xpath=" + _card("Student Details") + "/p[starts-with(normalize-space(),'Enrolment ID')]/a"

    # Course Details
    COURSE_NAME = "xpath=" + _card("Course Details") + "/p[1]"
    COURSE_LINES = "xpath=" + _card("Course Details") + "/p"

    # Amount Details
    AMOUNT_PAID = "xpath=" + _card("Amount Details") + "//span[normalize-space()='Amount Paid']/following-sibling::*[1]"
    REFUND_AMOUNT = "#refund-amount"
    FIELD_ERROR = "main [data-slot='field-error'], main [role='alert']"

    # Additional Information
    REFUND_REASON = "xpath=" + _card("Additional Information") + "//span[normalize-space()='Reason for Refund']/following-sibling::*[1]"
    PAYMENT_METHOD = "xpath=" + _card("Additional Information") + "//span[normalize-space()='Payment Method:']/following-sibling::*[1]"
    ADDED_BY = "xpath=" + _card("Additional Information") + "//p[starts-with(normalize-space(),'Added by ')]"

    # Follow-up
    FOLLOW_UP_CARD = "xpath=" + _titled_card("Follow-up")
    REMARKS_SO_FAR = "xpath=//main//span[normalize-space()='Remarks so far']/following-sibling::pre"
    REASON_GROUPS = "xpath=//main//fieldset[legend[normalize-space()='Reasons for the refund']]/div/div"
    REASON_CHECKBOXES = "xpath=//main//fieldset[legend[normalize-space()='Reasons for the refund']]//input[@type='checkbox']"
    REMARKS_TEXTAREA = "#refund-remarks"
    SAVE_REMARKS = "xpath=//main//button[normalize-space()='Save remarks']"

    # Bank details (Offline refunds only)
    BANK_CARD = "xpath=" + _titled_card("Bank details")
    BANK_FIELDS = {
        "Account holder name": "bank-holder",
        "Account number": "bank-number",
        "IFSC code": "bank-ifsc",
        "Bank name": "bank-name",
        "Payment screenshot": "refund-screenshot",
        "UTR number": "refund-utr",
    }

    # Actions
    ACTION_LABELS = (
        "Follow-Up",
        "To Process",
        "Fund Transferred",
        "Cancel To Process",
        "Process Refund",
        "Cancel Refund",
    )
    CLOSE_LINK = "xpath=//main//a[@data-slot='button'][normalize-space()='Close']"
    DIALOG = "[role='alertdialog'], [role='dialog']"
    TOAST = "[data-sonner-toast], [role='status']"

    RADIO_GROUPS = {
        "contacted": "contacted-parent",
        "discontinue": "discontinue",
    }

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ load
    def url(self, request_id: int | str) -> str:
        return f"{self.base_url}{self.PATH}/{request_id}"

    def open(self, request_id: int | str) -> "RefundDetailsPage":
        self.open_url(self.url(request_id))
        return self

    def reload(self) -> "RefundDetailsPage":
        self.page.reload()
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "RefundDetailsPage":
        self.wait_until(lambda: self.exists(self.STUDENT_NAME) or self.exists(self.LOAD_ERROR),
                        "Refund request details did not finish loading")
        if self.exists(self.LOAD_ERROR):
            raise AssertionError(f"Details page shows \"This page couldn't load\" at {self.page.url}")
        return self

    # ---------------------------------------------------------------- header
    def subtitle(self) -> str:
        return self.text_of(self.SUBTITLE)

    def subtitle_parts(self) -> tuple[int, str, str]:
        """'#2844 · rt · NEET Repeater 2027' -> (2844, 'rt', 'NEET Repeater 2027')."""
        parts = [p.strip() for p in self.subtitle().split("·")]
        if len(parts) < 3:
            raise AssertionError(f"Unexpected subtitle {self.subtitle()!r}")
        return int(parts[0].lstrip("#")), parts[1], " · ".join(parts[2:])

    def status(self) -> str:
        return self.text_of(self.STATUS_BADGE)

    # --------------------------------------------------------------- student
    def student_name(self) -> str:
        return self.text_of(self.STUDENT_NAME)

    def eps_link(self):
        return self.visible(self.EPS_LINK)

    def enrolment_link(self):
        return self.visible(self.ENROLMENT_LINK)

    def eps_id(self) -> str:
        return self.eps_link().inner_text().strip()

    def enrolment_id(self) -> str:
        return self.enrolment_link().inner_text().strip()

    def open_eps_link(self) -> None:
        self._follow(self.EPS_LINK)

    def open_enrolment_link(self) -> None:
        self._follow(self.ENROLMENT_LINK)

    def _follow(self, selector: str) -> None:
        """Click a link and wait until it opens (same tab or a new tab).

        If nothing happens within 5 s the link is clicked again with a DOM
        click. If that also does nothing the test fails with the link's text
        and target.
        """
        before = self.page.url
        pages_before = len(self.page.context.pages)
        link = self.visible(selector)
        text, href = link.inner_text().strip(), link.get_attribute("href")
        self.scroll_center(link)

        def opened():
            return self.page.url != before or len(self.page.context.pages) > pages_before

        try:
            link.click(timeout=5000)
        except Exception:
            pass  # e.g. covered for a moment; the DOM click below handles it
        if not self.try_wait(opened, 5):
            self.loc(selector).first.evaluate("el => el.click()")
            if not self.try_wait(opened, self.timeout):
                raise AssertionError(f"Clicking the link {text!r} did not open {href}; still on {self.page.url}")
        if len(self.page.context.pages) > pages_before:  # opened in a new tab
            self.page = self.page.context.pages[-1]
        self.page.wait_for_load_state("domcontentloaded")

    # ---------------------------------------------------------------- course
    def course_name(self) -> str:
        return self.text_of(self.COURSE_NAME)

    def course_field(self, label: str) -> str:
        """Value of 'Mentor:', 'Sale Owner:' or 'Activated:' in Course Details.

        Returns '' when the line is missing.
        """
        self.visible(self.COURSE_NAME)
        for text in self.loc(self.COURSE_LINES).all_inner_texts():
            text = text.strip()
            if text.lower().startswith(label.lower().rstrip(":") + ":"):
                return text.split(":", 1)[1].strip()
        return ""

    def course_details(self) -> dict[str, str]:
        return {
            "course": self.course_name(),
            "mentor": self.course_field("Mentor"),
            "sales_owner": self.course_field("Sale Owner"),
            "activated": self.course_field("Activated"),
        }

    def activation_date(self) -> date:
        return datetime.strptime(self.course_field("Activated"), "%d %b %Y").date()

    # ---------------------------------------------------------------- amount
    def amount_paid_text(self) -> str:
        return self.text_of(self.AMOUNT_PAID)

    def amount_paid(self) -> int:
        return rupees(self.amount_paid_text())

    def refund_amount_input(self):
        return self.visible(self.REFUND_AMOUNT)

    def refund_amount_value(self) -> str:
        return self.refund_amount_input().input_value()

    def enter_refund_amount(self, value: str | int) -> None:
        """Replace the refund amount and leave the field. Never submits."""
        field = self.refund_amount_input()
        self.scroll_center(field)
        field.fill("")
        if str(value):
            field.press_sequentially(str(value))
        field.press("Tab")

    def refund_amount_error(self) -> str:
        """Error text the user can see for the refund amount, or ''."""
        group = self.loc(f"{self.REFUND_AMOUNT} >> xpath=ancestor::*[@data-slot='field'][1]")
        texts = []
        if group.count():
            texts += self.texts_in(group.first, "xpath=.//*[not(self::label)][not(self::input)]")
        texts += self.texts(self.FIELD_ERROR)
        return " ".join(texts)

    def texts_in(self, scope, selector: str) -> list[str]:
        items = scope.locator(selector)
        return [items.nth(i).inner_text().strip() for i in range(items.count())
                if items.nth(i).is_visible() and items.nth(i).inner_text().strip()]

    def refund_amount_is_flagged_invalid(self) -> bool:
        """True if the user is shown that the amount is wrong."""
        if self.refund_amount_input().get_attribute("aria-invalid") == "true":
            return True
        return bool(self.refund_amount_error())

    # ------------------------------------------------------------ additional
    def refund_reason(self) -> str:
        return self.text_of(self.REFUND_REASON)

    def payment_method(self) -> str:
        return self.text_of(self.PAYMENT_METHOD)

    def added_by_text(self) -> str:
        return self.text_of(self.ADDED_BY)

    # ------------------------------------------------------------- follow-up
    def has_follow_up_form(self) -> bool:
        return self.exists(self.FOLLOW_UP_CARD)

    def _radios(self, group: str):
        radios = self.loc(f"main input[type='radio'][name='{self.RADIO_GROUPS[group]}']")
        return [radios.nth(i) for i in range(radios.count())]

    @staticmethod
    def _label_of(control) -> str:
        return control.locator("xpath=ancestor::label[1]").inner_text().strip()

    def radio_options(self, group: str) -> list[str]:
        return [self._label_of(r) for r in self._radios(group)]

    def radio_value(self, group: str) -> str | None:
        """'Yes', 'No' or None when nothing is selected."""
        for radio in self._radios(group):
            if radio.is_checked():
                return self._label_of(radio)
        return None

    def radios_enabled(self, group: str) -> bool:
        radios = self._radios(group)
        return bool(radios) and all(r.is_enabled() for r in radios)

    def choose_radio(self, group: str, answer: str) -> None:
        """Pick 'Yes' or 'No'. Never submits."""
        for radio in self._radios(group):
            if self._label_of(radio).lower() == answer.lower():
                label = radio.locator("xpath=ancestor::label[1]")
                self.scroll_center(label)
                label.click()
                self.wait_until(radio.is_checked, f"{group}={answer} did not get selected")
                return
        raise AssertionError(f"No {answer!r} option for {group}: {self.radio_options(group)}")

    def remarks_so_far(self) -> str:
        found = self.loc(self.REMARKS_SO_FAR)
        return found.first.inner_text().strip() if found.count() else ""

    def reason_groups(self) -> dict[str, list[str]]:
        """{'Financial Issues': ['Financial crisis', ...], ...}"""
        groups = {}
        boxes = self.loc(self.REASON_GROUPS)
        for i in range(boxes.count()):
            group = boxes.nth(i)
            title = group.locator("xpath=./span")
            if title.count():
                groups[title.first.inner_text().strip()] = [t.strip() for t in group.locator("label").all_inner_texts()]
        return groups

    def _reason_checkbox(self, reason: str):
        selector = ("xpath=//main//fieldset[legend[normalize-space()='Reasons for the refund']]"
                    f"//label[normalize-space()={self.xpath_literal(reason)}]/input[@type='checkbox']")
        box = self.loc(selector).first
        box.wait_for(state="attached")
        return box

    def toggle_reason(self, reason: str) -> bool:
        """Click a reason checkbox. Returns its new checked state. Never submits."""
        box = self._reason_checkbox(reason)
        label = box.locator("xpath=ancestor::label[1]")
        before = box.is_checked()
        self.scroll_center(label)
        label.click()
        self.wait_until(lambda: box.is_checked() != before, f"Reason {reason!r} did not toggle")
        return box.is_checked()

    def selected_reasons(self) -> list[str]:
        boxes = self.loc(self.REASON_CHECKBOXES)
        return [self._label_of(boxes.nth(i)) for i in range(boxes.count()) if boxes.nth(i).is_checked()]

    def type_remark(self, text: str) -> None:
        """Type in 'Additional remarks'. Never submits."""
        area = self.visible(self.REMARKS_TEXTAREA)
        self.scroll_center(area)
        area.fill(text)

    def remark_text(self) -> str:
        return self.visible(self.REMARKS_TEXTAREA).input_value()

    def has_save_remarks(self) -> bool:
        return self.any_visible(self.SAVE_REMARKS)

    def save_remarks(self) -> str:
        """CHANGES DATA. Click 'Save remarks' and return the feedback shown."""
        self._click_button(self.SAVE_REMARKS)
        return self.wait_for_feedback()

    # ---------------------------------------------------------- bank details
    def has_bank_details(self) -> bool:
        return self.exists(self.BANK_CARD)

    def bank_field(self, label: str):
        return self.loc(f"#{self.BANK_FIELDS[label]}").first

    def bank_field_labels(self) -> list[str]:
        return [label for label, field_id in self.BANK_FIELDS.items() if self.exists(f"label[for='{field_id}']")]

    def fill_bank_field(self, label: str, value: str) -> None:
        """Type into a bank field, or give a file path for the screenshot. Never submits."""
        field = self.bank_field(label)
        self.scroll_center(field)
        if field.get_attribute("type") == "file":
            field.set_input_files(value)
        else:
            field.fill(value)

    def bank_field_value(self, label: str) -> str:
        return self.bank_field(label).input_value()

    # --------------------------------------------------------------- actions
    def _action(self, label: str) -> str:
        return f"xpath=//main//button[normalize-space()={self.xpath_literal(label)}]"

    def visible_actions(self) -> list[str]:
        return [label for label in self.ACTION_LABELS if self.any_visible(self._action(label))]

    def action_enabled(self, label: str) -> bool:
        buttons = self.loc(self._action(label))
        return bool(buttons.count()) and buttons.first.is_enabled() and buttons.first.get_attribute("aria-disabled") != "true"

    def has_close_link(self) -> bool:
        return self.any_visible(self.CLOSE_LINK)

    def close(self) -> None:
        self._follow(self.CLOSE_LINK)
        self.wait_until(lambda: re.search(r"/finance/refund-requests/?(\?|$)", self.page.url))

    def go_back_to_list(self) -> None:
        self._follow(self.BACK_LINK)
        self.wait_until(lambda: re.search(r"/finance/refund-requests/?(\?|$)", self.page.url))

    def click_action(self, label: str, confirm: bool = True) -> str:
        """CHANGES DATA. Click an action button, confirm the dialog if one
        opens, and return the feedback text (toast, error or dialog text)."""
        self._click_button(self._action(label))
        if confirm:
            self._confirm_dialog_if_any()
        return self.wait_for_feedback()

    def _confirm_dialog_if_any(self) -> None:
        if not self.try_wait(lambda: self.any_visible(self.DIALOG), 3):
            return
        dialog = self.visible_items(self.DIALOG)[-1]
        buttons = dialog.locator("button")
        confirm = [buttons.nth(i) for i in range(buttons.count())
                   if buttons.nth(i).is_visible()
                   and buttons.nth(i).inner_text().strip().lower() not in {"cancel", "close", "no", ""}]
        if confirm:
            confirm[-1].click()

    def wait_for_feedback(self, seconds: int = 10) -> str:
        """Text of the first toast or visible error after a submit, or ''."""

        def feedback():
            for selector in (self.TOAST, self.FIELD_ERROR):
                found = self.texts(selector)
                if found:
                    return found[0]
            return False

        return self.try_wait(feedback, seconds) or ""

    # --------------------------------------------------------------- helpers
    def _click_button(self, selector: str) -> None:
        button = self.visible(selector)
        self.scroll_center(button)
        button.click()

    def page_text(self) -> str:
        return self.text_of("main")
