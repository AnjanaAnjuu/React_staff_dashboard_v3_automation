"""Page object for Update Remarks on a student's page (/students/<id>).

v3: the Remarks section has an icon button (aria-label "Update Remarks") that
opens a dialog "Update Remarks" with one textarea "Remarks" (#remarks), plus
Cancel, Save and Close (X). The box is filled with the current remark and has
the cursor in it. Save stays disabled until the text changes (spaces only
don't count). Over 2000 characters, Save shows "Keep remarks to 2000
characters or fewer." Saving replaces the remark (it is one field, not a
history) and shows the toast "Student details saved.". Saving an empty box
removes the remark, and the section then says "No remarks".

Old dashboard (/staff-dashboard/user/<id>/): "Update Remark" button, dialog
"Student Remark" with a "Remark" textarea and a Submit button that is always
enabled, no length limit. Both dashboards read and write the same remark.

Only ``save()`` changes data.
"""

from __future__ import annotations

import re

from playwright.sync_api import Page

from page.base_page import BasePage

_SET_TEXTAREA_JS = """
(el, value) => {
  el.focus();
  Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(el, value);
  el.dispatchEvent(new Event('input', {bubbles: true}));
}
"""

_OVERFLOW_JS = """
(section) => ({
  section: section.scrollWidth > section.clientWidth + 1,
  page: document.documentElement.scrollWidth > window.innerWidth,
})
"""


class UpdateRemarksPage(BasePage):
    SECTION = "main section[aria-labelledby='remarks-heading']"
    OPEN_BUTTON = "main section[aria-labelledby='remarks-heading'] button[aria-label='Update Remarks']"
    DIALOG = "xpath=//*[@role='dialog'][.//h2[normalize-space()='Update Remarks']]"
    TITLE = "[role='dialog'] h2"
    LABEL = "[role='dialog'] label[for='remarks']"
    TEXTAREA = "[role='dialog'] #remarks"
    SAVE = "[role='dialog'] button[type='submit']"
    CANCEL = "xpath=//*[@role='dialog']//button[normalize-space()='Cancel']"
    CLOSE = "xpath=//*[@role='dialog']//button[@aria-label='Close' or normalize-space()='Close']"
    FIELD_ERROR = "[role='dialog'] [data-slot='field-error'], [role='dialog'] [role='alert']"
    TOAST = "[data-sonner-toast]"

    EMPTY_TEXT = "No remarks"
    LIMIT = 2000
    LIMIT_MESSAGE = "Keep remarks to 2000 characters or fewer."

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------ open/close
    def has_open_button(self) -> bool:
        return self.any_visible(self.OPEN_BUTTON)

    def open_button_name(self) -> str:
        button = self.visible(self.OPEN_BUTTON)
        return (button.get_attribute("aria-label") or button.inner_text()).strip()

    def open_dialog(self) -> "UpdateRemarksPage":
        button = self.visible(self.OPEN_BUTTON)
        self.scroll_center(button)
        button.click()
        self.wait_until(self.is_open, "Update Remarks did not open")
        return self

    def is_open(self) -> bool:
        return self.any_visible(self.TEXTAREA)

    def _close_with(self, action) -> None:
        action()
        self.wait_until(lambda: not self.is_open(), "Update Remarks did not close")

    def cancel(self) -> None:
        self._close_with(lambda: self.loc(self.CANCEL).first.click())

    def close_with_x(self) -> None:
        self._close_with(lambda: self.visible_items(self.CLOSE)[-1].click())

    def close_with_escape(self) -> None:
        self._close_with(self.press_escape)

    # --------------------------------------------------------------- reading
    def title(self) -> str:
        return self.text_of(self.TITLE)

    def label(self) -> str:
        return self.text_of(self.LABEL)

    def value(self) -> str:
        return self.loc(self.TEXTAREA).first.input_value()

    def textarea_has_focus(self) -> bool:
        return self.loc(self.TEXTAREA).first.evaluate("el => document.activeElement === el")

    def max_length(self) -> int | None:
        """The box's maxlength, or None when it has none."""
        value = self.loc(self.TEXTAREA).first.evaluate("el => el.maxLength")
        return value if value and value > 0 else None

    def shows_character_count(self) -> bool:
        """True if the dialog shows something like '120/2000' or '1880 left'."""
        text = self.loc("[role='dialog']").last.inner_text()
        return bool(re.search(rf"\d+\s*/\s*{self.LIMIT}|\d+\s+(characters? )?left", text))

    def save_enabled(self) -> bool:
        return self.loc(self.SAVE).first.is_enabled()

    def errors(self) -> list[str]:
        return self.texts(self.FIELD_ERROR)

    def toasts(self) -> list[str]:
        return self.texts(self.TOAST, visible_only=False)

    def shown_remark(self) -> str:
        """The remark under the Remarks heading ('No remarks' when empty)."""
        text = self.visible(self.SECTION).inner_text().strip()
        return text.split("\n", 1)[1].strip() if "\n" in text else ""

    def section_has_html(self, tag: str = "b") -> bool:
        return self.loc(f"{self.SECTION} {tag}").count() > 0

    def overflow(self) -> dict:
        """{'section': bool, 'page': bool}: does the remark spill out sideways?"""
        return self.visible(self.SECTION).evaluate(_OVERFLOW_JS)

    # --------------------------------------------------------------- typing
    def type_remark(self, text: str) -> None:
        """Replace the box's text the way a user types. Never saves."""
        box = self.loc(self.TEXTAREA).first
        box.fill("")
        if text:
            box.press_sequentially(text)

    def paste_remark(self, text: str) -> None:
        """Replace the box's text all at once (like a paste; fast for long text)."""
        self.loc(self.TEXTAREA).first.evaluate(_SET_TEXTAREA_JS, text)

    # ----------------------------------------------------------------- save
    def save(self) -> dict:
        """CHANGES DATA. Press Save; report {'closed', 'errors', 'toasts'}.

        The section below updates a moment after the dialog closes, so when
        the dialog closes this also waits until it shows the saved text.
        """
        saved = self.value()
        self.loc(self.SAVE).first.click()
        self.wait_until(lambda: not self.is_open() or self.errors(), "Save neither closed nor showed an error")
        closed = not self.is_open()
        if closed:
            expected = " ".join(saved.split()) or self.EMPTY_TEXT
            self.wait_until(lambda: " ".join(self.shown_remark().split()) == expected,
                            f"Remarks section never showed the saved text; it shows {self.shown_remark()[:80]!r}")
        return {"closed": closed, "errors": self.errors() if not closed else [], "toasts": self.toasts()}
