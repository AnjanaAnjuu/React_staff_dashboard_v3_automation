"""Page object for Delete Student in the Danger zone of /students/<id>.

Clicking "Delete Student" opens a confirmation popup. Cancel (or X / Escape)
must close it and leave the student untouched. Confirming permanently removes
the student and their data.

Only ``confirm_delete()`` deletes anything; the tests call it only for a
student named in DELETE_STUDENT_ID with RUN_MUTATING_TESTS=true.
"""

from __future__ import annotations

from playwright.sync_api import Page

from page.base_page import BasePage

_LAST_POPUP = "(//*[@role='alertdialog' or @role='dialog'])[last()]"


class DeleteStudentPage(BasePage):
    OPEN_BUTTON = "xpath=//main//button[normalize-space()='Delete Student']"
    POPUP = "[role='alertdialog'], [role='dialog']"
    CANCEL = f"xpath={_LAST_POPUP}//button[normalize-space()='Cancel']"
    CLOSE = f"xpath={_LAST_POPUP}//button[@aria-label='Close' or normalize-space()='Close']"
    CONFIRM = f"xpath={_LAST_POPUP}//button[contains(normalize-space(),'Delete') and not(normalize-space()='Cancel')]"
    CONFIRM_INPUT = f"xpath={_LAST_POPUP}//input[not(@type='hidden')]"
    TOAST = "[data-sonner-toast]"
    DANGER_ZONE_TEXT = "Permanently remove the student and their data. This can't be undone."

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ open
    def has_delete_button(self) -> bool:
        return self.exists(self.OPEN_BUTTON)

    def open_popup(self) -> "DeleteStudentPage":
        button = self.visible(self.OPEN_BUTTON)
        self.scroll_center(button)
        button.click()
        self.wait_until(self.is_open, "Delete Student popup did not open")
        return self

    def _popup(self):
        found = self.visible_items(self.POPUP)
        return found[-1] if found else None

    def is_open(self) -> bool:
        return self._popup() is not None

    # --------------------------------------------------------------- reading
    def role(self) -> str:
        return self._popup().get_attribute("role")

    def text(self) -> str:
        return self._popup().inner_text()

    def title(self) -> str:
        heads = self._popup().locator("h2, [data-slot$='title']")
        return heads.first.inner_text().strip() if heads.count() else self.text().split("\n")[0].strip()

    def buttons(self) -> list[str]:
        buttons = self._popup().locator("button")
        out = []
        for i in range(buttons.count()):
            b = buttons.nth(i)
            if b.is_visible():
                out.append(b.inner_text().strip() or b.get_attribute("aria-label") or "")
        return out

    def has_cancel(self) -> bool:
        return self.exists(self.CANCEL)

    def confirm_button(self):
        found = self.visible_items(self.CONFIRM)
        return found[0] if found else None

    def confirm_enabled(self) -> bool:
        button = self.confirm_button()
        return bool(button) and button.is_enabled()

    def focused_button_text(self) -> str:
        return self.js(
            "() => { const el = document.activeElement;"
            " return el && el.tagName === 'BUTTON' ? (el.innerText || el.getAttribute('aria-label') || '').trim() : ''; }"
        )

    def needs_typed_confirmation(self) -> bool:
        return self.exists(self.CONFIRM_INPUT)

    # --------------------------------------------------------------- closing
    def cancel(self) -> None:
        self.loc(self.CANCEL).first.click()
        self.wait_until(lambda: not self.is_open(), "Cancel did not close the popup")

    def close_with_x(self) -> None:
        self.visible_items(self.CLOSE)[-1].click()
        self.wait_until(lambda: not self.is_open())

    def close_with_escape(self) -> None:
        self.press_escape()
        self.wait_until(lambda: not self.is_open())

    def type_confirmation(self, text: str) -> None:
        self.loc(self.CONFIRM_INPUT).first.fill(text)

    # ---------------------------------------------------------------- delete
    def confirm_delete(self) -> dict:
        """PERMANENTLY DELETES THE STUDENT. Press the popup's Delete button."""
        start = self.page.url
        self.confirm_button().click()
        self.wait_until(lambda: self.page.url != start or not self.is_open(),
                        "Delete neither closed the popup nor left the page")
        return {"url": self.page.url, "popup_open": self.is_open(),
                "toasts": self.texts(self.TOAST, visible_only=False)}
