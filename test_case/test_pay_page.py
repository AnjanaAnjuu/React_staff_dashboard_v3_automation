"""Tests for the Student Pay Page (/pay/<token>), the public page a student
opens from the payment link. No staff login is needed (except TestStaffLink).

Two develop students were made for these tests (see test_data/pay_page_data.py):
* "offline": EMI enrolment converted to Ordinary Payment -> "Pay ₹<amount>"
  on the instalment that is due.
* "online": EMI enrolment on Razorpay autopay -> "Set Up EMI Autopay".

No test pays: the ``pay_page`` fixture blocks every write, and the failure
tests answer the blocked request with a fake reply.

When "Pay" or "Set Up EMI Autopay" fails, a message shows at the top for
about 5 seconds: the server's own message, "Couldn't open the payment page.
Please try again." when there is none, or "Couldn't reach the server..." when
the network is down.

Known v3 bugs (test_bug_*, fail until fixed):
* PAY-2  A ₹0 enrolment says "Your course fee is fully paid" while the schedule
         says "No payments yet."

Run (develop only, the records live there):
    BASE_URL=https://develop.staff-dashboard-v3.pages.dev pytest test_case/test_pay_page.py -v
"""

from __future__ import annotations

import json
import os

import pytest

from page.pay_page import PayPage
from test_data import pay_page_data as data


@pytest.fixture(autouse=True)
def _develop_only(settings):
    if "develop" not in settings.base_url and not os.getenv("PAY_ANY_HOST"):
        pytest.skip("Pay page test data lives on the develop server: set BASE_URL to develop")


@pytest.fixture
def offline(pay_page) -> PayPage:
    return pay_page(data.OFFLINE)


@pytest.fixture
def online(pay_page) -> PayPage:
    return pay_page(data.ONLINE)


SERVER_MESSAGE = "This payment can't be started right now."
# failure -> (how the blocked request is answered, the message the student should see)
FAILURES = {
    "network down": (lambda route: route.abort(), PayPage.NO_CONNECTION),
    "server error": (lambda route: route.fulfill(status=500, body="Server Error"), PayPage.START_FAILED),
    "rejected with a message": (lambda route: route.fulfill(
        status=400, content_type="application/json",
        body=json.dumps({"code": "rejected", "message": SERVER_MESSAGE})), SERVER_MESSAGE),
}


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_and_title(self, offline):
        assert offline.heading() == "Course Payment"
        assert offline.page.title() == "Course Payment · Eduport"

    def test_intro(self, offline):
        assert offline.intro() == PayPage.INTRO_TEXT

    def test_footer(self, offline):
        text = offline.body_text()
        assert PayPage.FOOTER_TEXT in text
        assert PayPage.HELP_TEXT in text

    def test_loads_without_login(self, offline):
        assert "/pay/" in offline.current_url()
        assert "Log in" not in offline.body_text()

    def test_no_console_errors(self, pay_page):
        page = pay_page()
        errors = []
        page.page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.open(data.OFFLINE)
        page.page.wait_for_timeout(1500)
        assert errors == []

    def test_nothing_is_sent_on_load(self, offline):
        offline.page.wait_for_timeout(1500)
        assert offline.sent == []


# ---------------------------------------------------------------------------
# Student and amounts
# ---------------------------------------------------------------------------
class TestDetails:
    @pytest.mark.parametrize("which, name, phone", [("offline", data.OFFLINE_NAME, data.OFFLINE_PHONE),
                                                    ("online", data.ONLINE_NAME, data.ONLINE_PHONE)])
    def test_student_details(self, request, which, name, phone):
        d = request.getfixturevalue(which).details()
        assert d["Student"] == name
        assert d["Registered phone"] == phone
        assert d["Course"] == data.COURSE
        assert d["Enrolment"] == "Pending"

    def test_amount_due_is_the_fee_before_any_payment(self, offline):
        assert offline.amount_due() == data.FEE
        assert offline.amount_line() == {"Course fee": data.FEE, "Paid": 0}

    def test_columns(self, offline):
        assert [c.lower() for c in offline.column_headers()] == [c.lower() for c in PayPage.COLUMNS]

    @pytest.mark.parametrize("which", ["offline", "online"])
    def test_schedule(self, request, which):
        rows = request.getfixturevalue(which).schedule()
        assert [(r.label, r.amount) for r in rows] == data.SCHEDULE
        assert rows[0].due_date == data.FIRST_DUE_DATE
        assert all(r.status == "Pending" for r in rows)

    def test_schedule_adds_up_to_the_fee(self, offline):
        assert sum(r.amount for r in offline.schedule()) == offline.amount_line()["Course fee"]

    def test_due_dates_are_a_month_apart(self, offline):
        months = [r.due_date.split(" ", 1)[1] for r in offline.schedule()]
        assert months == ["Dec 2026", "Jan 2027", "Feb 2027", "Mar 2027"]

    def test_paid_count_and_progress(self, offline):
        assert offline.paid_summary() == f"0 of {len(data.SCHEDULE)} paid"
        assert offline.progress() == {"label": "Instalments paid", "now": "0", "max": "100"}

    @pytest.mark.parametrize("which, tok", [("offline", data.OFFLINE), ("online", data.ONLINE)])
    def test_page_matches_the_api(self, request, which, tok):
        page = request.getfixturevalue(which)
        status, api = page.api_json(data.API_BASE, tok)
        assert status == 200
        assert page.amount_due() == api["amounts"]["due"]
        assert page.amount_line() == {"Course fee": api["amounts"]["total_fee"], "Paid": api["amounts"]["paid"]}
        assert [(r.label, r.amount) for r in page.schedule()] == [(s["label"], s["amount"]) for s in api["schedule"]]


# ---------------------------------------------------------------------------
# Offline: ordinary payment, one "Pay" button on the instalment that is due
# ---------------------------------------------------------------------------
class TestOffline:
    def test_pay_button_on_the_due_instalment_only(self, offline):
        rows = offline.schedule()
        assert rows[0].action == f"Pay ₹{rows[0].amount:,}"
        assert all(r.action == "" for r in rows[1:])

    def test_no_autopay(self, offline):
        assert not offline.has_autopay()
        assert "EMI autopay" not in offline.body_text()

    def test_pay_starts_one_request_and_shows_the_overlay(self, offline):
        offline.fake_reply(lambda route: None)  # hold the request open
        offline.pay()
        offline.wait_until(lambda: PayPage.OVERLAY_TEXT in offline.overlay_text(), "No overlay")
        assert offline.write_paths() == ["pay-emi"]

    def test_second_click_is_blocked_while_starting(self, offline):
        offline.fake_reply(lambda route: None)
        offline.pay()
        offline.wait_until(lambda: offline.sent, "Pay sent nothing")
        with pytest.raises(Exception):
            offline.loc(PayPage.PAY_BUTTONS).first.click(timeout=1500)
        assert len(offline.sent) == 1

    @pytest.mark.parametrize("failure", list(FAILURES))
    def test_failed_pay_shows_an_error(self, offline, failure):
        reply, message = FAILURES[failure]
        offline.fake_reply(reply)
        offline.pay()
        assert offline.wait_for_message(message)
        offline.wait_for_overlay_to_close()
        assert offline.pay_buttons(), "Pay should be offered again after a failure"


# ---------------------------------------------------------------------------
# Online: Razorpay EMI autopay
# ---------------------------------------------------------------------------
class TestOnline:
    def test_autopay_card(self, online):
        assert online.has_autopay()
        assert "Set up EMI autopay so each instalment is paid on its due date." in online.body_text()

    def test_no_pay_buttons(self, online):
        assert online.pay_buttons() == []
        assert all(r.action == "" for r in online.schedule())

    def test_autopay_starts_one_request_and_shows_the_overlay(self, online):
        online.fake_reply(lambda route: None)
        online.start_autopay()
        online.wait_until(lambda: PayPage.OVERLAY_TEXT in online.overlay_text(), "No overlay")
        assert online.write_paths() == ["razorpay-subscription"]

    @pytest.mark.parametrize("failure", list(FAILURES))
    def test_failed_autopay_setup_shows_an_error(self, online, failure):
        reply, message = FAILURES[failure]
        online.fake_reply(reply)
        online.start_autopay()
        assert online.wait_for_message(message)
        online.wait_for_overlay_to_close()
        assert online.has_autopay(), "Set Up EMI Autopay should be offered again after a failure"

    def test_error_message_goes_away(self, online):
        online.fake_reply(FAILURES["server error"][0])
        online.start_autopay()
        online.wait_for_message(PayPage.START_FAILED)
        online.wait_until(lambda: PayPage.START_FAILED not in online.body_text(),
                          "The error message never went away", timeout=15)


# ---------------------------------------------------------------------------
# Other enrolment states
# ---------------------------------------------------------------------------
class TestOtherStates:
    def test_discontinued_enrolment_is_closed(self, pay_page):
        page = pay_page(data.DISCONTINUED)
        assert page.heading() == PayPage.CLOSED_TITLE
        assert data.CLOSED_TEXT in page.body_text()
        assert page.pay_buttons() == [] and not page.has_autopay()

    def test_free_enrolment_has_nothing_to_pay(self, pay_page):
        page = pay_page(data.FREE_ACTIVE)
        assert page.amount_due() == 0
        assert page.details()["Enrolment"] == "Active"
        assert page.pay_buttons() == [] and not page.has_autopay()

    def test_bug_free_enrolment_is_not_called_fully_paid(self, pay_page):
        """PAY-2: a ₹0 enrolment says 'fully paid' while the schedule says 'No payments yet.'"""
        text = pay_page(data.FREE_ACTIVE).body_text()
        assert not ("fully paid" in text and "No payments yet." in text)

    def test_expired_enrolment_offers_the_unpaid_instalment(self, pay_page):
        page = pay_page(data.EXPIRED_WITH_DUE)
        rows = page.schedule()
        assert page.details()["Enrolment"] == "Expired"
        assert page.amount_due() == sum(r.amount for r in rows if r.status != "Paid")
        assert [r.action for r in rows if r.status == "Paid"] == [""]
        assert [r.action for r in rows if r.status != "Paid"] == [f"Pay ₹{r.amount:,}" for r in rows if r.status != "Paid"]


# ---------------------------------------------------------------------------
# Invalid links
# ---------------------------------------------------------------------------
class TestInvalidLinks:
    @pytest.mark.parametrize("case", list(data.INVALID_LINKS))
    def test_page_says_the_link_is_not_valid(self, pay_page, case):
        page = pay_page(data.INVALID_LINKS[case])
        assert page.heading() == PayPage.INVALID_TITLE
        assert PayPage.INVALID_TEXT in page.body_text()
        assert page.details() == {}

    @pytest.mark.parametrize("case", list(data.INVALID_LINKS))
    def test_api_rejects_the_link(self, pay_page, case):
        status, body = pay_page().api_json(data.API_BASE, data.INVALID_LINKS[case])
        assert status == 404
        assert "student" not in body

    def test_empty_token_is_page_not_found(self, pay_page):
        page = pay_page("")
        assert page.heading() == "Page not found"


# ---------------------------------------------------------------------------
# Phone size
# ---------------------------------------------------------------------------
class TestMobile:
    @pytest.mark.parametrize("tok", [data.OFFLINE, data.ONLINE], ids=["offline", "online"])
    def test_no_sideways_scroll(self, pay_page, tok):
        page = pay_page(tok, viewport=data.MOBILE)
        scroll, width = page.scroll_width()
        assert scroll <= width

    def test_pay_button_fits_on_a_phone(self, pay_page):
        page = pay_page(data.OFFLINE, viewport=data.MOBILE)
        box = page.loc(PayPage.PAY_BUTTONS).first.bounding_box()
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= data.MOBILE["width"]


# ---------------------------------------------------------------------------
# Same as the old pay page
# ---------------------------------------------------------------------------
class TestOldPage:
    @pytest.mark.parametrize("tok", [data.OFFLINE, data.ONLINE], ids=["offline", "online"])
    def test_old_page_shows_the_same_amounts(self, pay_page, tok):
        old = pay_page()
        old.open_url(data.OLD_PAY_URL + tok + "/")
        old.wait_until(lambda: "Payment Schedule" in old.body_text(), "Old pay page did not load", timeout=60)
        text = old.body_text()
        assert f"₹{data.FEE}.00" in text
        for _, amount in data.SCHEDULE:
            assert f"₹{amount}\t" in text


# ---------------------------------------------------------------------------
# Staff side: the link on the enrolment's Payments page
# ---------------------------------------------------------------------------
class TestStaffLink:
    @pytest.mark.parametrize("enrolment, tok", [(data.OFFLINE_ENROLMENT, data.OFFLINE),
                                                (data.ONLINE_ENROLMENT, data.ONLINE)], ids=["offline", "online"])
    def test_payments_page_shows_the_pay_link(self, enrolment_payments, settings, enrolment, tok):
        page = enrolment_payments(enrolment)
        assert page.pay_link() == f"{settings.base_url.rstrip('/')}/pay/{tok}"
        assert page.has_copy_button()

    def test_autopay_state_matches_the_pay_page(self, enrolment_payments):
        assert enrolment_payments(data.OFFLINE_ENROLMENT).field("Autopay") == "Not applicable"
        assert enrolment_payments(data.ONLINE_ENROLMENT).field("Autopay") == "Pending"
