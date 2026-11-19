"""Tests for one refund request: /finance/refund-requests/<id>.

Two kinds of tests:

* Read-only (default). They open the page, read it, type into fields and
  tick boxes, but never click Save remarks or an action button.
* Changing data (class TestActionsThatChangeData). They click Save remarks,
  Follow-Up, To Process, Fund Transferred and Cancel Refund. They run only with
  RUN_MUTATING_TESTS=true and an ID for each flow (see test_data/refund_data.py).

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_refund_details.py -v
"""

from __future__ import annotations

import base64
import re
import time
from datetime import date

import pytest

from test_data import refund_data as data

RUPEES_FORMAT = re.compile(r"^₹[\d,]+(\.\d{1,2})?$")
EPS_FORMAT = re.compile(r"^EPS\d+$")
REASON_CATEGORIES = [
    "Financial Issues",
    "Academic / Faculty-Related Concerns",
    "Course Content Issues",
    "Technical Issues",
    "Mentorship Issues",
    "BDE / Admission Support Issues",
    "Time Management Issues",
    "Other Issues",
]
PENDING_ACTIONS = ["Follow-Up", "To Process", "Fund Transferred", "Cancel Refund"]
TO_PROCESS_ACTIONS = ["Cancel To Process", "Process Refund", "Cancel Refund"]


def require_status(page, expected: str, env_var: str):
    """Skip (not fail) when the test record has moved to another status."""
    actual = page.status()
    if actual != expected:
        pytest.skip(f"Request #{page.subtitle_parts()[0]} is now {actual!r}, not {expected!r}. "
                    f"Point {env_var} at a {expected} request.")


@pytest.fixture
def details(open_details):
    """The Pending request used by the read-only tests."""
    page = open_details(data.DETAILS_REQUEST_ID)
    require_status(page, "Pending", "REFUND_DETAILS_ID")
    return page


# ---------------------------------------------------------------------------
# Header and Student Details
# ---------------------------------------------------------------------------
class TestStudentDetails:
    def test_header_shows_request_id_student_and_course(self, details):
        request_id, student, course = details.subtitle_parts()
        assert request_id == data.DETAILS_REQUEST_ID
        assert student, "Student name is missing from the header"
        assert course, "Course is missing from the header"
        assert details.status() in data.STATUSES

    def test_student_name_is_shown(self, details):
        name = details.student_name()
        assert name, "Student Details does not show the student name"
        assert name == details.subtitle_parts()[1], (
            f"Student Details says {name!r} but the header says {details.subtitle_parts()[1]!r}")

    def test_eps_id_is_a_link_to_the_student_profile(self, details):
        eps = details.eps_id()
        assert EPS_FORMAT.match(eps), f"EPS ID looks wrong: {eps!r}"
        href = details.eps_link().get_attribute("href")
        assert href.rstrip("/").endswith(f"/students/{eps[3:]}"), f"EPS ID {eps} links to {href}"

    def test_clicking_eps_id_opens_student_profile(self, details):
        eps = details.eps_id()
        details.open_eps_link()
        assert re.search(rf"/students/{eps[3:]}/?$", details.page.url), details.page.url
        details.wait_until(lambda: eps in details.page_text(),
                           f"Student profile did not show {eps}")
        assert "Student Details" in details.page_text()

    def test_enrolment_id_is_a_link_to_the_enrolment(self, details):
        enrolment = details.enrolment_id()
        assert enrolment.isdigit(), f"Enrolment ID looks wrong: {enrolment!r}"
        href = details.enrolment_link().get_attribute("href")
        assert href.rstrip("/").endswith(f"/enrolments/{enrolment}/payments"), f"Enrolment ID {enrolment} links to {href}"

    def test_clicking_enrolment_id_opens_enrolment_page(self, details):
        enrolment = details.enrolment_id()
        eps = details.eps_id()
        course = details.course_name()
        details.open_enrolment_link()
        assert f"/enrolments/{enrolment}" in details.page.url, details.page.url
        details.wait_until(lambda: "Payments" in details.page_text(),
                           "Enrolment payments page did not load")
        text = details.page_text()
        assert course in text, f"Enrolment page does not show the course {course!r}"
        assert eps in details.page.title(), f"Enrolment page is for another student: {details.page.title()!r}"


# ---------------------------------------------------------------------------
# Course Details
# ---------------------------------------------------------------------------
class TestCourseDetails:
    def test_course_matches_header(self, details):
        assert details.course_name() == details.subtitle_parts()[2]

    @pytest.mark.parametrize("field, label", [
        ("mentor", "Mentor"),
        ("sales_owner", "Sale Owner"),
        ("activated", "Activated"),
    ])
    def test_course_detail_is_shown(self, details, field, label):
        value = details.course_details()[field]
        assert value and value.lower() not in {"null", "none", "-", "—"}, (
            f"Course Details: {label!r} is missing or empty ({value!r})")

    def test_activation_date_is_a_real_past_date(self, details):
        activated = details.activation_date()  # fails if not like '9 Nov 2026'
        assert activated <= date.today(), f"Activation date {activated} is in the future"


# ---------------------------------------------------------------------------
# Amount Details: refund must be > 0 and <= amount paid
# ---------------------------------------------------------------------------
class TestAmount:
    def test_amount_paid_is_shown_in_rupees(self, details):
        text = details.amount_paid_text()
        assert RUPEES_FORMAT.match(text), f"Amount Paid is not formatted as rupees: {text!r}"
        assert details.amount_paid() > 0

    def test_refund_amount_is_prefilled_within_limits(self, details):
        value = details.refund_amount_value()
        assert value, "Refund Amount is empty"
        assert 0 < float(value) <= details.amount_paid(), (
            f"Prefilled refund {value} is not between 0 and amount paid {details.amount_paid()}")

    @pytest.mark.parametrize("case", ["one rupee", "amount paid", "amount paid - 1"])
    def test_valid_refund_amount_is_accepted(self, details, case):
        paid = details.amount_paid()
        value = {"one rupee": 1, "amount paid": paid, "amount paid - 1": paid - 1}[case]
        details.enter_refund_amount(value)
        assert details.refund_amount_value() == str(value)
        assert not details.refund_amount_is_flagged_invalid(), (
            f"Valid refund {value} (paid {paid}) shows an error: {details.refund_amount_error()!r}")

    @pytest.mark.parametrize("case", ["zero", "negative", "more than paid", "empty"])
    def test_invalid_refund_amount_shows_error(self, details, case):
        """Typing a wrong amount must show an error before anything is submitted."""
        paid = details.amount_paid()
        value = {"zero": 0, "negative": -50, "more than paid": paid + 1, "empty": ""}[case]
        details.enter_refund_amount(value)
        assert details.refund_amount_is_flagged_invalid(), (
            f"Refund Amount accepted {value!r} ({case}) with no error. Amount paid is {paid}; "
            f"the refund must be more than 0 and not more than {paid}.")


# ---------------------------------------------------------------------------
# Additional Information: refund reason and method
# ---------------------------------------------------------------------------
class TestAdditionalInformation:
    def test_refund_reason_is_shown(self, details):
        reason = details.refund_reason()
        assert reason and reason.lower() not in {"null", "none", "-"}, "Reason for Refund is empty"

    def test_refund_method_is_online_or_offline(self, details):
        assert details.payment_method() in data.MODES

    def test_added_by_shows_readable_date(self, details):
        text = details.added_by_text()
        assert re.match(r"^Added by .+ on \d{1,2} \w{3} \d{4}", text), (
            f"'Added by' shows a raw timestamp: {text!r}. Expected e.g. 'Added by Naveen on 21 Oct 2026, 11:03 AM'")


# ---------------------------------------------------------------------------
# Follow-up form (nothing is submitted here)
# ---------------------------------------------------------------------------
class TestFollowUpForm:
    def test_contacted_parent_defaults_to_yes(self, details):
        assert details.radio_options("contacted") == ["Yes", "No"]
        assert details.radio_value("contacted") == "Yes"

    def test_contacted_parent_can_be_changed_to_no_and_back(self, details):
        details.choose_radio("contacted", "No")
        assert details.radio_value("contacted") == "No"
        details.choose_radio("contacted", "Yes")
        assert details.radio_value("contacted") == "Yes"

    def test_discontinue_has_yes_or_no_selected(self, details):
        assert details.radio_options("discontinue") == ["Yes", "No"]
        assert details.radio_value("discontinue") in {"Yes", "No"}, "Discontinue has no answer selected"

    @pytest.mark.parametrize("answer", ["Yes", "No"])
    def test_discontinue_can_be_selected(self, details, answer):
        details.choose_radio("discontinue", answer)
        assert details.radio_value("discontinue") == answer

    def test_all_reason_categories_are_listed(self, details):
        groups = details.reason_groups()
        assert list(groups) == REASON_CATEGORIES
        assert all(groups.values()), f"A reason category has no options: {groups}"

    def test_reason_can_be_selected_and_cleared(self, details):
        reason = "Delay in resolving reported issues"
        assert details.toggle_reason(reason) is True
        assert reason in details.selected_reasons()
        assert details.toggle_reason(reason) is False
        assert reason not in details.selected_reasons()

    def test_remark_box_accepts_text(self, details):
        details.type_remark("Automated test remark - not saved")
        assert details.remark_text() == "Automated test remark - not saved"

    def test_save_remarks_button_is_shown(self, details):
        assert details.has_save_remarks()


# ---------------------------------------------------------------------------
# Bank details (Offline refunds)
# ---------------------------------------------------------------------------
class TestBankDetails:
    def test_offline_refund_asks_for_bank_details(self, details):
        if details.payment_method() != "Offline":
            pytest.skip("Request is Online; bank details are only for Offline refunds")
        assert details.has_bank_details()
        assert details.bank_field_labels() == list(details.BANK_FIELDS)

    def test_screenshot_accepts_images_only(self, details):
        if not details.has_bank_details():
            pytest.skip("No bank details on this request")
        assert details.bank_field("Payment screenshot").get_attribute("accept") == "image/*"

    def test_bank_fields_accept_typing(self, details):
        if not details.has_bank_details():
            pytest.skip("No bank details on this request")
        values = {
            "Account holder name": "Test Holder",
            "Account number": "000011112222",
            "IFSC code": "SBIN0000001",
            "Bank name": "Test Bank",
            "UTR number": "UTRTEST000001",
        }
        for label, value in values.items():
            details.fill_bank_field(label, value)
        assert {label: details.bank_field_value(label) for label in values} == values

    def test_online_refund_has_no_bank_details(self, open_details):
        page = open_details(data.ACTIVE_REQUEST_ID)
        if page.payment_method() != "Online":
            pytest.skip(f"Request #{data.ACTIVE_REQUEST_ID} is not Online")
        assert not page.has_bank_details()


# ---------------------------------------------------------------------------
# Buttons shown for each status (nothing is clicked except Close)
# ---------------------------------------------------------------------------
class TestButtons:
    def test_pending_request_shows_all_actions(self, details):
        assert details.visible_actions() == PENDING_ACTIONS
        disabled = [a for a in PENDING_ACTIONS if not details.action_enabled(a)]
        assert not disabled, f"Disabled buttons on a Pending request: {disabled}"
        assert details.has_close_link()

    def test_to_process_request_shows_next_actions(self, open_details):
        page = open_details(data.ACTIVE_REQUEST_ID)
        require_status(page, "To Process", "REFUND_ACTIVE_ID")
        assert page.visible_actions() == TO_PROCESS_ACTIONS

    def test_processed_request_has_no_actions(self, open_details):
        page = open_details(data.PROCESSED_REQUEST_ID)
        require_status(page, "Processed", "REFUND_PROCESSED_ID")
        assert page.visible_actions() == []
        assert not page.has_save_remarks()

    def test_processed_request_follow_up_is_read_only(self, open_details):
        page = open_details(data.PROCESSED_REQUEST_ID)
        require_status(page, "Processed", "REFUND_PROCESSED_ID")
        editable = [g for g in page.RADIO_GROUPS if page.radios_enabled(g)]
        assert not editable, (
            f"Processed request #{data.PROCESSED_REQUEST_ID}: follow-up answers can still be changed: {editable}")

    def test_processed_refund_is_not_more_than_amount_paid(self, open_details):
        page = open_details(data.PROCESSED_REQUEST_ID)
        require_status(page, "Processed", "REFUND_PROCESSED_ID")
        paid, refund = page.amount_paid(), float(page.refund_amount_value() or 0)
        assert 0 < refund <= paid, (
            f"Processed request #{data.PROCESSED_REQUEST_ID} refunded ₹{refund:g} but Amount Paid is ₹{paid}")

    def test_close_goes_back_to_list(self, details):
        details.close()
        assert details.page.url.rstrip("/").endswith("/finance/refund-requests")


# ---------------------------------------------------------------------------
# Flows that CHANGE DATA. Opt-in only.
# ---------------------------------------------------------------------------
mutating = pytest.mark.skipif(
    not data.RUN_MUTATING_TESTS, reason="Changes data: set RUN_MUTATING_TESTS=true and the REFUND_*_ID to use")

# A 1x1 PNG, used as the payment screenshot.
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")


def pending_request(open_details, request_id, env_var):
    if not request_id:
        pytest.skip(f"Set {env_var} to a throwaway Pending request")
    page = open_details(request_id)
    require_status(page, "Pending", env_var)
    return page


def wait_for_status(page, expected, seconds=20):
    """Reload until the status badge shows ``expected``; return the last status."""
    deadline = time.time() + seconds
    status = page.status()
    while status != expected and time.time() < deadline:
        time.sleep(2)
        status = page.reload().status()
    return status


@mutating
class TestActionsThatChangeData:
    # -- Save remarks ---------------------------------------------------
    def test_save_remarks_without_reason_or_remark_is_rejected(self, open_details):
        page = pending_request(open_details, data.REMARK_REQUEST_ID, "REFUND_REMARK_ID")
        before = page.remarks_so_far()
        feedback = page.save_remarks()
        assert feedback, "Saving an empty remark showed no message at all"
        assert page.reload().remarks_so_far() == before, (
            f"An empty remark was saved. Message shown: {feedback!r}")

    def test_save_remarks_with_reason_and_remark(self, open_details):
        page = pending_request(open_details, data.REMARK_REQUEST_ID, "REFUND_REMARK_ID")
        remark = f"Automated test remark {int(time.time())}"
        page.toggle_reason("Delay in resolving reported issues")
        page.type_remark(remark)
        feedback = page.save_remarks()
        history = page.reload().remarks_so_far()
        assert remark in history, f"Remark not in 'Remarks so far' after saving. Message: {feedback!r}"
        assert "Delay in resolving reported issues" in history

    def test_save_remarks_with_reason_only(self, open_details):
        page = pending_request(open_details, data.REMARK_REQUEST_ID, "REFUND_REMARK_ID")
        before = page.remarks_so_far()
        page.toggle_reason("Network issues")
        feedback = page.save_remarks()
        after = page.reload().remarks_so_far()
        assert after != before and "Network issues" in after, (
            f"Saving a reason without a remark did not add it. Message: {feedback!r}")

    # -- Contacted parent = No ------------------------------------------
    def test_to_process_is_blocked_when_parent_not_contacted(self, open_details):
        """Assumption: a refund can't move on before the parent is contacted."""
        page = pending_request(open_details, data.CONTACT_NO_REQUEST_ID, "REFUND_CONTACT_NO_ID")
        page.choose_radio("contacted", "No")
        feedback = page.click_action("To Process")
        status = page.reload().status()
        assert status == "Pending", (
            f"With 'Have you contacted the parent?' = No, To Process went through "
            f"(status is now {status!r}). Message: {feedback!r}")

    # -- Follow-Up ------------------------------------------------------
    def test_follow_up(self, open_details):
        page = pending_request(open_details, data.FOLLOW_UP_REQUEST_ID, "REFUND_FOLLOW_UP_ID")
        page.type_remark("Automated test: follow up")
        feedback = page.click_action("Follow-Up")
        status = wait_for_status(page, data.STATUS_AFTER["Follow-Up"])
        assert status == "Follow Up", f"After Follow-Up the status is {status!r}. Message: {feedback!r}"

    # -- Refund amount checked on submit --------------------------------
    @pytest.mark.parametrize("case", ["zero", "more than paid"])
    def test_to_process_rejects_wrong_amount(self, open_details, case):
        page = pending_request(open_details, data.PROCESS_REQUEST_ID, "REFUND_PROCESS_ID")
        paid = page.amount_paid()
        page.enter_refund_amount(0 if case == "zero" else paid + 1)
        feedback = page.click_action("To Process")
        status = page.reload().status()
        assert status == "Pending", (
            f"To Process accepted a refund of {case} (paid {paid}); status is now {status!r}. Message: {feedback!r}")

    # -- To Process, then Fund Transferred / Process Refund -------------
    def test_to_process_then_fund_transferred(self, open_details, tmp_path):
        page = pending_request(open_details, data.PROCESS_REQUEST_ID, "REFUND_PROCESS_ID")
        refund = page.amount_paid()

        # Step 1: Pending -> To Process
        page.enter_refund_amount(refund)
        page.choose_radio("contacted", "Yes")
        page.type_remark("Automated test: to process")
        feedback = page.click_action("To Process")
        status = wait_for_status(page, "To Process")
        assert status == "To Process", f"After To Process the status is {status!r}. Message: {feedback!r}"
        assert "Cancel To Process" in page.visible_actions()

        # Step 2: To Process -> Processed
        final = next((a for a in ("Fund Transferred", "Process Refund") if a in page.visible_actions()), None)
        assert final, f"No Fund Transferred / Process Refund button. Buttons: {page.visible_actions()}"

        if page.has_bank_details():
            # Without bank details the transfer must not go through.
            feedback = page.click_action(final)
            assert page.reload().status() == "To Process", (
                f"{final} went through with empty bank details. Message: {feedback!r}")
            screenshot = tmp_path / "transfer.png"
            screenshot.write_bytes(PNG_1PX)
            page.fill_bank_field("Account holder name", "Test Holder")
            page.fill_bank_field("Account number", "000011112222")
            page.fill_bank_field("IFSC code", "SBIN0000001")
            page.fill_bank_field("Bank name", "Test Bank")
            page.fill_bank_field("Payment screenshot", str(screenshot))
            page.fill_bank_field("UTR number", f"UTRTEST{int(time.time())}")

        feedback = page.click_action(final)
        status = wait_for_status(page, data.STATUS_AFTER[final])
        assert status == "Processed", f"After {final} the status is {status!r}. Message: {feedback!r}"
        assert page.visible_actions() == [], f"Processed request still has buttons: {page.visible_actions()}"

    # -- Cancel ---------------------------------------------------------
    def test_cancel_refund(self, open_details):
        page = pending_request(open_details, data.CANCEL_REQUEST_ID, "REFUND_CANCEL_ID")
        page.type_remark("Automated test: cancel")
        feedback = page.click_action("Cancel Refund")
        status = wait_for_status(page, data.STATUS_AFTER["Cancel Refund"])
        assert status == "Cancelled", f"After Cancel Refund the status is {status!r}. Message: {feedback!r}"
        assert page.visible_actions() == [], f"Cancelled request still has buttons: {page.visible_actions()}"
