"""Tests for one student's page: /students/<id>.

All tests are read-only: they read the page and follow links, and never click
Edit details, Update Remarks, Add Enrolment, Add Exam Registration,
Discontinue An Enrolment or Delete Student.

Tests that check a known bug are normal tests: they FAIL until it is fixed,
and the message says what went wrong. README.md lists them.

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_student_details.py -v
"""

from __future__ import annotations

import re
from datetime import date, datetime

import pytest

from page.student_details_page import StudentDetailsPage
from test_data import student_details_data as data

EPS_FORMAT = re.compile(r"^EPS\d+$")
PHONE_FORMAT = re.compile(r"^\+91 \d{5} \d{5}$")
RUPEES = re.compile(r"^₹-?[\d,]+(\.\d{1,2})?$")


@pytest.fixture
def student(open_student) -> StudentDetailsPage:
    """The student with a premium subscription and a trial."""
    return open_student(data.STUDENT_ID)


@pytest.fixture
def new_student(open_student) -> StudentDetailsPage:
    """A brand-new student with nothing on their account."""
    return open_student(data.NEW_STUDENT_ID)


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
class TestHeader:
    def test_heading(self, student):
        assert student.text_of(StudentDetailsPage.HEADING) == "Student Details"

    def test_eps_id_matches_url(self, student):
        assert EPS_FORMAT.match(student.eps_id())
        assert student.eps_id() == f"EPS{data.STUDENT_ID}"

    def test_browser_tab_title_has_eps_id(self, student):
        assert student.page.title().startswith(f"EPS{data.STUDENT_ID}"), student.page.title()

    def test_name_is_shown(self, student):
        assert student.name() and student.name() != "No name"

    def test_student_without_name_says_no_name(self, new_student):
        """A student who never set a name. The old dashboard showed the phone here."""
        assert new_student.name() in ("No name", new_student.field("Registered phone").replace(" ", "").lstrip("+"))

    def test_joined_date_is_real_and_not_in_future(self, student):
        joined = student.joined_at()  # fails if not like '9 Nov 2026, 11:14 AM'
        assert joined <= datetime.now(), f"Joined {joined} is in the future"


# ---------------------------------------------------------------------------
# Profile fields
# ---------------------------------------------------------------------------
class TestProfileFields:
    def test_all_fields_in_order(self, student):
        assert list(student.fields()) == StudentDetailsPage.FIELD_LABELS

    def test_registered_phone_format_and_call_link(self, student):
        phone = student.field("Registered phone")
        assert PHONE_FORMAT.match(phone), f"Phone not like '+91 98765 43210': {phone!r}"
        assert student.field_link("Registered phone") == "tel:" + phone.replace(" ", "")

    def test_empty_fields_show_a_dash(self, new_student):
        blanks = [k for k, v in new_student.fields().items() if v == ""]
        none_texts = [k for k, v in new_student.fields().items() if v.lower() in ("none", "null")]
        assert not blanks, f"Blank fields: {blanks}"
        assert not none_texts, f"Fields showing 'None'/'null': {none_texts}"

    def test_date_of_birth_format(self, student):
        dob = student.field("Date of birth")
        if dob == "—":
            pytest.skip("Student has no date of birth")
        born = datetime.strptime(dob, "%d %b %Y").date()
        assert born < date.today()

    def test_lead_score_is_a_number(self, student):
        assert re.fullmatch(r"-?\d+", student.field("Lead score")), student.field("Lead score")

    def test_last_otp_is_not_shown_in_full(self, student):
        """Anyone viewing the page could log in as the student with a full OTP."""
        otp = student.field("Last OTP")
        assert not re.fullmatch(r"\d{4,6}", otp), (
            f"Last OTP is shown in full ({otp}). Mask it or show it only to admins.")

    def test_mentor_name_and_phone_are_shown(self, student):
        """The old dashboard showed Mentor Name and Mentor Phone in the profile."""
        mentor_fields = [k for k in student.fields() if "mentor" in k.lower()]
        assert mentor_fields, (
            "The profile has no mentor name or phone. The old dashboard showed both, "
            "so staff could call the mentor straight from the profile.")


# ---------------------------------------------------------------------------
# Remarks, tags and actions (never clicked)
# ---------------------------------------------------------------------------
class TestSectionsAndActions:
    def test_remarks_and_tags_sections(self, new_student):
        assert "No remarks" in new_student.remarks_text()
        assert "No tags" in new_student.tags_text()

    def test_all_action_buttons_are_there(self, student):
        assert student.visible_actions() == StudentDetailsPage.ACTION_BUTTONS

    def test_danger_zone_explains_delete(self, student):
        text = student.page_text()
        assert "Danger zone" in text
        assert "This can't be undone" in text


# ---------------------------------------------------------------------------
# Subscriptions
# ---------------------------------------------------------------------------
class TestSubscriptions:
    def test_premium_columns(self, student):
        assert student.premium_headers() == data.PREMIUM_COLUMNS

    def test_trial_columns(self, student):
        assert student.trial_headers() == data.TRIAL_COLUMNS

    def test_tab_counts_match_total(self, student):
        counts = student.subscription_tab_counts()
        assert set(counts) == {"Standard", "Monthly"}
        total = student.premium_total()
        assert total == sum(counts.values()), f"Tabs {counts} but '{total} in total'"

    def test_standard_rows_match_standard_count(self, student):
        assert len(student.premium()) == student.subscription_tab_counts()["Standard"]

    def test_status_is_known(self, student):
        bad = [(s.name, s.status) for s in student.premium() if s.status not in data.STATUSES]
        assert not bad, f"Unknown statuses: {bad}"

    def test_dates_are_filled(self, student):
        for s in student.premium():
            assert set(s.dates) == {"Created", "Activation", "Expiry", "Batch expiry"}, s.dates
            assert s.batch_expiry, f"{s.name}: no batch expiry"

    def test_expiry_not_after_batch_expiry(self, student):
        bad = [(s.name, s.dates) for s in student.premium() if s.expiry and s.batch_expiry and s.expiry > s.batch_expiry]
        assert not bad, f"Expiry after batch expiry: {bad}"

    def test_payment_amounts_are_rupees(self, student):
        for s in student.premium():
            assert set(s.payment) == {"Course fee", "Discount", "Paid", "Due"}, s.payment
            bad = {k: v for k, v in s.payment.items() if not RUPEES.match(v)}
            assert not bad, f"{s.name}: amounts not in rupees: {bad}"

    def test_due_is_fee_minus_discount_minus_paid(self, student):
        for s in student.premium():
            fee, discount, paid, due = (s.amount(k) for k in ("Course fee", "Discount", "Paid", "Due"))
            expected = max(fee - discount - paid, 0)
            assert due == expected, f"{s.name}: fee {fee} - discount {discount} - paid {paid} = {expected}, page says {due}"

    def test_people_are_listed(self, student):
        for s in student.premium():
            assert "Lead owner" in s.people, f"{s.name}: no lead owner: {s.people}"

    def test_trial_rows(self, student):
        trials = student.trials()
        assert trials, "Expected a trial subscription"
        for t in trials:
            assert t["status"] in data.STATUSES
            datetime.strptime(t["created"], "%d %b %Y, %I:%M %p")

    def test_new_student_has_empty_sections(self, new_student):
        assert "No premium subscriptions" in new_student.section_empty_message("Premium Subscriptions")
        assert "No trial subscriptions" in new_student.section_empty_message("Trial subscriptions")
        assert "No exam registrations" in new_student.section_empty_message("Exam registrations")
        assert new_student.subscription_tab_counts() == {"Standard": 0, "Monthly": 0}

    def test_active_subscription_has_not_expired(self, open_student):
        page = open_student(data.PAST_EXPIRY_STUDENT_ID)
        today = date.today()
        bad = [(s.name, s.dates.get("Expiry")) for s in page.premium() if s.status == "Active" and s.expiry and s.expiry < today]
        assert not bad, (
            f"Status is Active but the expiry date has already passed: {bad}. "
            "After a course change the expiry was set to the first EMI date.")

    def test_refund_amount_after_course_change(self, open_student):
        page = open_student(data.REFUND_STUDENT_ID)
        subs = page.premium()
        assert subs, "Student has no premium subscription"
        s = subs[0]
        paid, fee = s.amount("Paid"), s.amount("Course fee")
        assert paid > fee, f"Test data changed: paid {paid}, fee {fee}"
        assert rupees_or_zero(s.refund) == data.EXPECTED_REFUND, (
            f"Paid ₹{paid:,} for a ₹{fee:,} course, so the refund should be ₹{data.EXPECTED_REFUND:,}; "
            f"Refund Amount shows {s.refund!r}.")


def rupees_or_zero(text: str) -> int:
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else 0


# ---------------------------------------------------------------------------
# Sub-pages and navigation
# ---------------------------------------------------------------------------
class TestNavigation:
    @pytest.mark.parametrize("label, slug", list(StudentDetailsPage.TAB_LINKS.items()))
    def test_tab_links(self, student, label, slug):
        assert student.tab_link(label).endswith(f"/students/{data.STUDENT_ID}/{slug}")

    @pytest.mark.parametrize("label", list(data.SUB_PAGES))
    def test_sub_page_opens_and_links_back(self, student, label):
        sub = student.open_tab(label)
        assert sub.heading() == data.SUB_PAGES[label]
        assert f"EPS{data.STUDENT_ID}" in sub.page.title(), sub.page.title()
        assert sub.back_href().endswith(f"/students/{data.STUDENT_ID}")

    @pytest.mark.parametrize("label, empty_text", [
        ("Referrals", "hasn't referred anyone"),
        ("Attended exams", "hasn't attended any exams"),
        ("Staff activities", "No staff activity"),
    ])
    def test_new_student_sub_pages_say_empty(self, new_student, label, empty_text):
        assert empty_text in new_student.open_tab(label).page_text()

    def test_students_breadcrumb(self, student):
        assert student.back_to_students().rstrip("/").endswith("/students")

    @pytest.mark.parametrize("bad_id", data.MISSING_IDS)
    def test_missing_student_says_not_found(self, open_student, bad_id):
        page = open_student(bad_id)
        assert page.shows_not_found(), (
            f"/students/{bad_id} shows \"This page couldn't load… let the tech team know\" "
            "instead of 'Student not found'.")


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
class TestLayout:
    def test_subscription_columns_fit_on_a_laptop(self, student):
        student.page.set_viewport_size(dict(zip(("width", "height"), data.LAPTOP_SIZE)))
        student.wait_until_loaded()
        cut = student.premium_columns_cut_off()
        assert not cut, f"At {data.LAPTOP_SIZE[0]}px wide these Premium Subscriptions columns are cut off: {cut}"

    def test_no_sideways_page_scroll_on_phone(self, student):
        student.page.set_viewport_size(dict(zip(("width", "height"), data.PHONE_SIZE)))
        student.wait_until_loaded()
        assert not student.page_scrolls_sideways()
