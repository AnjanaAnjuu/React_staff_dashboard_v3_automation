"""Page Objects for Finance > Refund Requests (list and details pages)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Page

from page.base_page import BasePage, WaitTimeout

# Reads every row of the results table in one round trip. Using textContent
# also covers columns that are scrolled out of view inside the table wrapper.
_READ_ROWS_JS = """() => {
const headers = [...document.querySelectorAll('main table thead th')]
  .map(th => th.textContent.trim().toUpperCase());
return [...document.querySelectorAll('main table tbody tr')]
  .filter(tr => tr.querySelector('a[href*="/finance/refund-requests/"]'))
  .map(tr => {
    const cells = [...tr.children];
    const row = {};
    headers.forEach((h, i) => {
      row[h] = cells[i] ? cells[i].innerText.trim() : '';
    });
    const link = tr.querySelector('a[href*="/finance/refund-requests/"]');
    const box = link.getBoundingClientRect();
    row.__href = link.getAttribute('href');
    row.__details_text = link.innerText.trim();
    row.__details_label = link.getAttribute('aria-label') || '';
    row.__details_rendered = box.width > 0 && box.height > 0;
    return row;
  });
}"""


@dataclass(frozen=True)
class RefundRow:
    """One row of the refund requests table."""

    id: int
    created: str
    student_name: str
    eps_id: str
    course: str
    mentor: str
    paid: str
    refund: str
    mode: str
    status: str
    href: str
    details_text: str = ""
    details_label: str = ""
    details_rendered: bool = False

    @property
    def created_date(self) -> date:
        """Date part of the Created cell, for example ``9 Nov 2026``."""
        return datetime.strptime(self.created.splitlines()[0].strip(), "%d %b %Y").date()

    @staticmethod
    def amount(value: str) -> int:
        """Convert a rupee label such as ``₹23,600`` to ``23600``."""
        digits = value.replace("₹", "").replace(",", "").strip()
        return int(float(digits)) if digits else 0

    @classmethod
    def from_cells(cls, cells: dict[str, str]) -> "RefundRow":
        student_lines = [line.strip() for line in cells.get("STUDENT", "").splitlines() if line.strip()]
        eps_id = next((line for line in student_lines if line.upper().startswith("EPS")), "")
        name = next((line for line in student_lines if line != eps_id), "")
        return cls(
            id=int(cells.get("ID", "0") or 0),
            created=cells.get("CREATED", ""),
            student_name=name,
            eps_id=eps_id,
            course=cells.get("COURSE", ""),
            mentor=cells.get("MENTOR", ""),
            paid=cells.get("PAID", ""),
            refund=cells.get("REFUND", ""),
            mode=cells.get("MODE", ""),
            status=cells.get("STATUS", ""),
            href=cells.get("__href", ""),
            details_text=cells.get("__details_text", ""),
            details_label=cells.get("__details_label", ""),
            details_rendered=bool(cells.get("__details_rendered", False)),
        )


class RefundRequestsPage(BasePage):
    """The paginated, filterable list at ``/finance/refund-requests``."""

    PATH = "/finance/refund-requests"

    HEADING = "xpath=//main//h1[normalize-space()='Refund Requests']"
    SEARCH = "main input[type='search']"
    DATE_BUTTON = "xpath=//label[normalize-space()='Created']/following::button[1]"
    DATE_POPOVER = "[data-radix-popper-content-wrapper]"
    # The summary <p> also holds a loading-spinner <svg>, so match on contains().
    SHOWING = "xpath=//main//p[@aria-live='polite'][contains(normalize-space(), 'Showing ')]"
    EMPTY_STATE = "xpath=//main//*[starts-with(normalize-space(), 'No refund requests match')]"
    SERVER_DOWN = "xpath=//main//*[normalize-space()='The server is down']"
    TABLE_HEADERS = "main table thead th"
    ROW_LINKS = "main table tbody a[href*='/finance/refund-requests/']"
    PAGINATION = "nav[aria-label='Pagination']"
    PAGE_INFO = "nav[aria-label='Pagination'] [aria-live]"
    ROWS_PER_PAGE = "nav[aria-label='Pagination'] [role='combobox']"
    FIRST_PAGE = "nav[aria-label='Pagination'] button[aria-label='First page']"
    PREVIOUS_PAGE = "nav[aria-label='Pagination'] button[aria-label='Previous page']"
    NEXT_PAGE = "nav[aria-label='Pagination'] button[aria-label='Next page']"
    LAST_PAGE = "nav[aria-label='Pagination'] button[aria-label='Last page']"
    OPTION = "[role='option']"

    EXPECTED_COLUMNS = [
        "ID", "CREATED", "STUDENT", "COURSE", "MENTOR",
        "PAID", "REFUND", "MODE", "STATUS", "DETAILS",
    ]

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    # ----- navigation -------------------------------------------------
    def url(self, query: str = "") -> str:
        query = query.lstrip("?")
        return f"{self.base_url}{self.PATH}" + (f"?{query}" if query else "")

    def open(self, query: str = "") -> "RefundRequestsPage":
        self.open_url(self.url(query))
        return self

    def reload(self) -> "RefundRequestsPage":
        self.page.reload()
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "RefundRequestsPage":
        """Wait until the list shows results, the empty state, or an outage."""
        self.visible(self.HEADING)
        self.wait_until(
            lambda: self.any_visible(self.SHOWING) or self.any_visible(self.EMPTY_STATE)
            or self.any_visible(self.SERVER_DOWN),
            "Refund requests list did not finish loading",
        )
        if self.any_visible(self.SERVER_DOWN):
            raise RuntimeError("The dashboard reports that the API server is down.")
        return self

    # ----- read state -------------------------------------------------
    def query_params(self) -> dict[str, str]:
        parsed = parse_qs(urlparse(self.page.url).query)
        return {key: values[-1] for key, values in parsed.items()}

    def column_headers(self) -> list[str]:
        return [t.strip().upper() for t in self.loc(self.TABLE_HEADERS).all_text_contents()]

    def rows(self) -> list[RefundRow]:
        return [RefundRow.from_cells(cells) for cells in self.js(_READ_ROWS_JS)]

    def showing_text(self) -> str:
        return self.text_of(self.SHOWING) if self.any_visible(self.SHOWING) else ""

    def showing_range(self) -> tuple[int, int, int]:
        """Return (first, last, total) from ``Showing 1–50 of 1,842``."""
        text = self.showing_text().replace(",", "")
        numbers = [int(part) for part in text.replace("–", " ").replace("-", " ").split() if part.isdigit()]
        if len(numbers) != 3:
            raise AssertionError(f"Unexpected results summary: {text!r}")
        return numbers[0], numbers[1], numbers[2]

    def total_results(self) -> int:
        return 0 if self.is_empty() else self.showing_range()[2]

    def is_empty(self) -> bool:
        return self.any_visible(self.EMPTY_STATE)

    def empty_message(self) -> str:
        return self.text_of(self.EMPTY_STATE)

    def page_info(self) -> tuple[int, int]:
        """Return (current, total) from ``Page 2 of 37``."""
        numbers = [int(p) for p in self.text_of(self.PAGE_INFO).split() if p.isdigit()]
        return numbers[0], numbers[1]

    def is_enabled(self, selector: str) -> bool:
        return self.visible(selector).is_enabled()

    def filter_value(self, label: str) -> str:
        return self.text_of(self._combobox(label))

    def date_label(self) -> str:
        return self.text_of(self.DATE_BUTTON)

    def search_value(self) -> str:
        return self.visible(self.SEARCH).input_value()

    # ----- actions ----------------------------------------------------
    def select_filter(self, label: str, option_text: str) -> "RefundRequestsPage":
        """Choose an option in the Course, Mode or Status select."""
        self._choose(self._combobox(label), option_text)
        return self

    def filter_options(self, label: str) -> list[str]:
        return self.options_of(self._combobox(label))

    def rows_per_page_options(self) -> list[str]:
        return self.options_of(self.ROWS_PER_PAGE)

    def options_of(self, control_selector: str) -> list[str]:
        """Open a select, read its option labels, and close it again."""
        control = self.visible(control_selector)
        self.scroll_center(control)
        control.click()
        self.visible(self.OPTION)
        options = [t.strip() for t in self.loc(self.OPTION).all_inner_texts()]
        self.press_escape()
        self.loc(self.OPTION).first.wait_for(state="hidden")
        return options

    def pick_date_range(self, start: date, end: date) -> "RefundRequestsPage":
        """Choose a Created date range in the calendar and press Done."""
        self.click(self.DATE_BUTTON)
        self.visible(self.DATE_POPOVER)
        self._click_day(start)
        self._click_day(end)
        self._apply(lambda: self.click(
            "xpath=//*[@data-radix-popper-content-wrapper]//button[normalize-space()='Done']"))
        return self

    def _click_day(self, day: date) -> None:
        grid = "[data-radix-popper-content-wrapper] [role='grid']"
        target = (day.year, day.month)
        for _ in range(36):
            shown_label = self.visible(grid).get_attribute("aria-label") or ""
            shown = datetime.strptime(shown_label, "%B %Y")
            if (shown.year, shown.month) == target:
                break
            direction = "Previous" if target < (shown.year, shown.month) else "Next"
            self.click(f"[data-radix-popper-content-wrapper] button[aria-label='Go to the {direction} Month']")
            self.wait_until(lambda: (self.loc(grid).first.get_attribute("aria-label") or "") != shown_label)
        else:
            raise AssertionError(f"Could not reach {day:%B %Y} in the date picker")
        self.click(f"[data-radix-popper-content-wrapper] td[data-day='{day.isoformat()}'] button")

    def set_rows_per_page(self, size: int) -> "RefundRequestsPage":
        self._choose(self.ROWS_PER_PAGE, str(size))
        # The table can update before the app writes pageSize to the URL.
        self.wait_until(lambda: self.query_params().get("pageSize") == str(size),
                        f"pageSize={size} never appeared in the URL")
        return self

    def go_to(self, selector: str) -> "RefundRequestsPage":
        """Click a pagination button (FIRST_PAGE, NEXT_PAGE, …)."""
        self._apply(lambda: self.click(selector))
        return self

    def type_search(self, text: str, *, submit: bool = True) -> None:
        """Type into the search box like a user would.

        Does not wait for the results to change, so tests can assert on
        whether the list reacted or not.
        """
        box = self.visible(self.SEARCH)
        box.fill("")
        box.press_sequentially(text)
        if submit:
            box.press("Enter")

    def wait_for_total_below(self, total: int) -> bool:
        """True once the result count drops below ``total``; False on timeout."""
        return bool(self.try_wait(lambda: self.total_results() < total, self.timeout))

    def wait_for_total(self, expected: int, timeout_message: str = "") -> bool:
        return bool(self.try_wait(lambda: self.total_results() == expected, self.timeout))

    def open_details(self, request_id: int | None = None) -> "RefundRequestDetailsPage":
        selector = (self.ROW_LINKS if request_id is None
                    else f"main table tbody a[href$='/finance/refund-requests/{request_id}']")
        link = self.visible(selector)
        self.scroll_center(link)
        link.click()
        return RefundRequestDetailsPage(self.page, self.base_url, self.timeout).wait_until_loaded()

    # ----- helpers ----------------------------------------------------
    def _combobox(self, label: str) -> str:
        literal = self.xpath_literal(label)
        return (
            f"xpath=//main//button[@role='combobox'][@aria-label={literal} "
            f"or @aria-labelledby=//*[normalize-space()={literal}]/@id "
            f"or preceding-sibling::label[normalize-space()={literal}] "
            f"or ../preceding-sibling::label[normalize-space()={literal}] "
            f"or @id=//label[normalize-space()={literal}]/@for]"
        )

    def _choose(self, control_selector: str, option_text: str) -> None:
        control = self.visible(control_selector)
        if control.inner_text().strip() == option_text:
            return

        def pick() -> None:
            # Centre the control so the sticky header cannot cover it.
            self.scroll_center(control)
            control.click()
            option = self.loc(f"xpath=//*[@role='option' and normalize-space()={self.xpath_literal(option_text)}]").first
            option.wait_for(state="attached")
            # Centre the option so the list's scroll arrows cannot cover it.
            self.scroll_center(option)
            try:
                option.click(timeout=3000)
            except Exception:
                option.evaluate("el => el.click()")

        self._apply(pick)

    def _signature(self) -> tuple[str, str, str]:
        links = self.loc(self.ROW_LINKS)
        first_href = links.first.get_attribute("href") if links.count() else ""
        return self.page.url, self.showing_text(), first_href or ""

    def _apply(self, action) -> None:
        """Run an action that changes the list and wait for the new results."""
        before = self._signature()
        action()
        self.wait_until(lambda: self._signature() != before, "The refund list did not change after the action")
        self.wait_until_loaded()


class RefundRequestDetailsPage(BasePage):
    """The details page at ``/finance/refund-requests/<id>``."""

    HEADING = "xpath=//main//h1[normalize-space()='Refund Request Details']"
    SUBTITLE = "xpath=//main//h1/following::*[starts-with(normalize-space(), '#')][1]"
    BACK_LINK = "xpath=//main//a[normalize-space()='Refund Requests']"
    LOAD_ERROR = "xpath=//main//*[normalize-space()=\"This page couldn't load\"]"
    NOT_FOUND = "xpath=//main//*[contains(translate(normalize-space(), 'NOTFUD', 'notfud'), 'not found')]"
    REFUND_AMOUNT = "#refund-amount"
    ADDED_BY = "xpath=//main//*[starts-with(normalize-space(), 'Added by ') and not(*)]"
    ERROR_TEXT = "main [data-slot='field-error'], main [role='alert']"

    ACTION_BUTTONS = ("Cancel To Process", "Process Refund", "Cancel Refund")

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    def open(self, request_id: int | str) -> "RefundRequestDetailsPage":
        self.open_url(f"{self.base_url}{RefundRequestsPage.PATH}/{request_id}")
        return self

    def wait_until_loaded(self) -> "RefundRequestDetailsPage":
        self.wait_until(
            lambda: self.exists(self.SUBTITLE) or self.exists(self.LOAD_ERROR) or self.exists(self.NOT_FOUND),
            "Refund request details did not finish loading",
        )
        return self

    def has_loaded_request(self) -> bool:
        return self.exists(self.SUBTITLE)

    def subtitle(self) -> str:
        return self.text_of(self.SUBTITLE)

    def request_id(self) -> int:
        return int(self.subtitle().split("·")[0].strip().lstrip("#"))

    def page_text(self) -> str:
        return self.text_of("main")

    def shows_not_found(self) -> bool:
        return self.exists(self.NOT_FOUND)

    def shows_generic_error(self) -> bool:
        return self.exists(self.LOAD_ERROR)

    def visible_actions(self) -> list[str]:
        return [label for label in self.ACTION_BUTTONS
                if self.any_visible(f"xpath=//main//button[normalize-space()={self.xpath_literal(label)}]")]

    def added_by_text(self) -> str:
        return self.text_of(self.ADDED_BY)

    def refund_amount_input(self):
        return self.visible(self.REFUND_AMOUNT)

    def enter_refund_amount(self, value: str) -> None:
        """Type into the refund amount field. Never submits anything."""
        field = self.refund_amount_input()
        field.fill("")
        field.press_sequentially(str(value))
        field.press("Tab")

    def refund_amount_is_flagged_invalid(self) -> bool:
        # Only feedback the user can see counts. The browser's built-in number
        # limits (min/max) are ignored because nothing is shown to the user.
        if self.refund_amount_input().get_attribute("aria-invalid") == "true":
            return True
        return bool(self.texts(self.ERROR_TEXT))

    def go_back_to_list(self) -> RefundRequestsPage:
        self.click(self.BACK_LINK)
        return RefundRequestsPage(self.page, self.base_url, self.timeout).wait_until_loaded()


__all__ = ["RefundRequestsPage", "RefundRequestDetailsPage", "RefundRow", "WaitTimeout"]
