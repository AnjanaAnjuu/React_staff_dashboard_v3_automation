"""Page object for the Student Pay Page (/pay/<token>), the public page a
student opens from the payment link (no staff login).

v3 (Dec 2026):
* The token is base64("<enrolment id>U<student id>"), e.g. 2639526U779533.
  Staff find the link on /enrolments/<id>/payments ("Student Pay Page" + Copy).
* The page loads GET <api>/pay/<token> and shows:
  - "Course Payment" heading, "Amount due" card (Course fee, Paid) and a
    Student / Registered phone / Course / Enrolment (badge) list.
  - "EMI autopay" card with "Set Up EMI Autopay" when the enrolment is on
    Razorpay autopay (POST .../razorpay-subscription).
  - "Payment schedule": "<n> of <m> paid", progress bar, and a role=table with
    Instalment, Due date, Amount, Status, Actions. After "Convert to Ordinary
    Payment" the instalment that is due gets "Pay ₹<amount>" (POST .../pay-emi).
  - While a payment starts, an overlay (role=alert) says "Opening the secure
    payment page". If it fails, a message shows at the top for ~5 s: the
    server's message, "Couldn't open the payment page. Please try again.", or
    (no network) "Couldn't reach the server. Check your connection and try again."
* A wrong link: "This link isn't valid". A discontinued enrolment: "Payments are
  closed". An empty token: the app's "Page not found".

Old page: dev.eduport.co.in/payment/v2/razorpay/<same token>/ ("Set up EMI",
"Pay Now").

This page object never lets a payment start for real: ``block_writes()`` aborts
every non-GET request, and the failure tests answer them with fake replies.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass

from playwright.sync_api import Page, Route

from page.base_page import BasePage


def token(enrolment_id: int | str, student_id: int | str) -> str:
    """The pay link token: base64 of '<enrolment>U<student>'."""
    return base64.b64encode(f"{enrolment_id}U{student_id}".encode()).decode()


def rupees(text: str) -> int:
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else 0


@dataclass
class Instalment:
    label: str
    due_date: str
    amount: int
    status: str
    action: str  # button text, e.g. "Pay ₹3,001", or ""


class PayPage(BasePage):
    PATH = "/pay/"
    API = "/pay/"

    HEADING = "main h1"
    INTRO = "main h1 + p"
    AMOUNT_CARD = "main [data-slot='card']:has([data-slot='card-description']:text-is('Amount due'))"
    AMOUNT_DUE = f"{AMOUNT_CARD} [data-slot='card-title']"
    DETAILS = "main dl"
    SCHEDULE = "main [role='table'][aria-label='Payment schedule']"
    SCHEDULE_ROWS = f"{SCHEDULE} [role='row']:has([role='cell'])"
    PROGRESS = "main [role='progressbar']"
    AUTOPAY_BUTTON = "xpath=//main//button[normalize-space()='Set Up EMI Autopay']"
    PAY_BUTTONS = "xpath=//main//button[starts-with(normalize-space(),'Pay ')]"
    OVERLAY = "[role='alert']"
    FOOTER = "main footer, footer"

    INTRO_TEXT = "Review your enrolment and pay what's due to keep your course active."
    INVALID_TITLE = "This link isn't valid"
    INVALID_TEXT = "This payment link isn't valid. Ask your mentor for a new one."
    CLOSED_TITLE = "Payments are closed"
    OVERLAY_TEXT = "Opening the secure payment page"
    START_FAILED = "Couldn't open the payment page. Please try again."
    NO_CONNECTION = "Couldn't reach the server. Check your connection and try again."
    FOOTER_TEXT = "Payments are processed securely by our payment partner."
    HELP_TEXT = "Need help? Contact your mentor from the Eduport app."
    COLUMNS = ["Instalment", "Due date", "Amount", "Status", "Actions"]

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")
        self.sent: list[tuple[str, str]] = []  # (method, url) of every write the page tried
        self._fake = None

    # ------------------------------------------------------------- network
    def block_writes(self) -> "PayPage":
        """Abort every non-GET request (or answer it with ``fake_reply``)."""

        def guard(route: Route) -> None:
            req = route.request
            if req.method in ("GET", "HEAD", "OPTIONS"):
                route.continue_()
                return
            self.sent.append((req.method, req.url))
            if self._fake:
                self._fake(route)
            else:
                route.abort()

        self.page.route("**/*", guard)
        return self

    def fake_reply(self, handler) -> None:
        """handler(route) answers the next writes, e.g. lambda r: r.fulfill(status=500)."""
        self._fake = handler

    def write_paths(self) -> list[str]:
        return [url.rsplit("/", 1)[-1] for _, url in self.sent]

    # ---------------------------------------------------------------- load
    def url(self, tok: str) -> str:
        return f"{self.base_url}{self.PATH}{tok}"

    def open(self, tok: str) -> "PayPage":
        self.open_url(self.url(tok))
        return self.wait_until_loaded()

    def wait_until_loaded(self) -> "PayPage":
        self.wait_until(lambda: self.exists(self.HEADING) and self.heading() != "", "Pay page did not load",
                        timeout=max(self.timeout, 60))
        return self

    def api_json(self, api_base: str, tok: str) -> tuple[int, dict]:
        """GET <api_base>/pay/<token> (what the page loads). Returns (status, json or {})."""
        from urllib.parse import quote
        resp = self.page.request.get(f"{api_base.rstrip('/')}/pay/{quote(tok, safe='')}")
        try:
            body = resp.json()
        except Exception:
            body = {}
        return resp.status, body

    # ------------------------------------------------------------- reading
    def heading(self) -> str:
        return self.text_of(self.HEADING)

    def intro(self) -> str:
        return self.text_of(self.INTRO) if self.exists(self.INTRO) else ""

    def body_text(self) -> str:
        return self.text_of("body")

    def amount_due(self) -> int:
        return rupees(self.text_of(self.AMOUNT_DUE))

    def amount_line(self) -> dict[str, int]:
        """{'Course fee': 7999, 'Paid': 0}"""
        text = self.text_of(f"{self.AMOUNT_CARD} [data-slot='card-header'] p")
        return {k: rupees(v) for k, v in re.findall(r"(Course fee|Paid)\s*(₹[\d,]+)", text)}

    def details(self) -> dict[str, str]:
        """{'Student': ..., 'Registered phone': ..., 'Course': ..., 'Enrolment': 'Pending'}"""
        return self.js("""(sel) => Object.fromEntries([...document.querySelectorAll(sel + ' > div')]
            .map(d => [d.querySelector('dt').innerText.trim(), d.querySelector('dd').innerText.trim()]))""",
                       self.DETAILS) if self.exists(self.DETAILS) else {}

    def column_headers(self) -> list[str]:
        return [t.strip() for t in self.loc(f"{self.SCHEDULE} [role='columnheader']").all_inner_texts()]

    def schedule(self) -> list[Instalment]:
        rows = self.js("""(sel) => [...document.querySelectorAll(sel)].map(r =>
            [...r.querySelectorAll('[role=cell]')].map(c => c.innerText.trim()))""", self.SCHEDULE_ROWS)
        return [Instalment(r[0], r[1], rupees(r[2]), r[3], r[4] if len(r) > 4 else "") for r in rows]

    def paid_summary(self) -> str:
        """'0 of 4 paid'"""
        m = re.search(r"\d+ of \d+ paid", self.body_text())
        return m.group(0) if m else ""

    def progress(self) -> dict:
        el = self.loc(self.PROGRESS).first
        return {"label": el.get_attribute("aria-label"), "now": el.get_attribute("aria-valuenow"),
                "max": el.get_attribute("aria-valuemax")}

    def has_autopay(self) -> bool:
        return self.any_visible(self.AUTOPAY_BUTTON)

    def pay_buttons(self) -> list[str]:
        return [t.strip() for t in self.loc(self.PAY_BUTTONS).all_inner_texts()]

    def overlay_text(self) -> str:
        return " ".join(self.texts(self.OVERLAY))

    def scroll_width(self) -> tuple[int, int]:
        w = self.js("() => [document.documentElement.scrollWidth, window.innerWidth]")
        return w[0], w[1]

    # ------------------------------------------------------------- actions
    def start_autopay(self) -> None:
        self.visible(self.AUTOPAY_BUTTON).click()

    def pay(self, index: int = 0) -> None:
        self.loc(self.PAY_BUTTONS).nth(index).click()

    def wait_for_overlay_to_close(self, timeout: float = 15) -> None:
        self.wait_until(lambda: not self.any_visible(self.OVERLAY), "The payment overlay never closed", timeout=timeout)

    def wait_for_message(self, text: str, timeout: float = 10) -> bool:
        """Wait for a message (e.g. the failed-payment toast, shown for ~5 s) to appear."""
        self.wait_until(lambda: text in self.body_text(), f"{text!r} never appeared", timeout=timeout)
        return True


class EnrolmentPaymentsPage(BasePage):
    """Staff side: /enrolments/<id>/payments, where the "Student Pay Page" link is shown.
    Read only here: nothing is converted, added or shared."""

    PATH = "/enrolments/{}/payments"
    READY = "xpath=//main//*[normalize-space()='Student Pay Page']"
    PAY_LINK = "main a[href*='/pay/']"
    COPY = "main button[aria-label='Copy pay page link']"

    def __init__(self, page: Page, base_url: str, timeout: int = 20) -> None:
        super().__init__(page, timeout)
        self.base_url = base_url.rstrip("/")

    def url(self, enrolment_id: int | str) -> str:
        return f"{self.base_url}{self.PATH.format(enrolment_id)}"

    def wait_until_loaded(self) -> "EnrolmentPaymentsPage":
        self.wait_until(lambda: self.exists(self.PAY_LINK), "Payments page did not show the pay link",
                        timeout=max(self.timeout, 90))
        return self

    def pay_link(self) -> str:
        return self.loc(self.PAY_LINK).first.get_attribute("href") or ""

    def has_copy_button(self) -> bool:
        return self.any_visible(self.COPY)

    def field(self, label: str) -> str:
        """Value under a label such as 'Autopay' or 'Pending Amount'."""
        text = self.text_of("main")
        m = re.search(rf"(?:^|\n){re.escape(label)}\n+([^\n]+)", text)
        return m.group(1).strip() if m else ""
