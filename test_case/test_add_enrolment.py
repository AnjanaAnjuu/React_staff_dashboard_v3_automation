"""Tests for Add Enrolment on a student's page (/students/<id>).

Known v3 bugs (test_bug_*):
* ADE-1  EMI with a balance that doesn't split evenly: the form's first payment
         + balance is ₹1 short of the fee, and Review quietly adds the ₹1 to the
         first payment.

Read-only by default: they fill the form, open the Review screen and close
the dialog, but never press "Confirm enrolment". TestCreateEnrolment really
creates an enrolment and runs only with RUN_MUTATING_TESTS=true and
ENROL_CREATE_STUDENT_ID.

Several students are used (ENROL_STUDENT_IDS) so one odd record can't hide a bug.

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_add_enrolment.py -v
"""

from __future__ import annotations

import re

import pytest

from page.add_enrolment_page import AddEnrolmentPage, rupees
from test_data import enrolment_data as data


@pytest.fixture
def form(add_enrolment) -> AddEnrolmentPage:
    return add_enrolment(data.MAIN_STUDENT)


@pytest.fixture
def paid_form(form) -> AddEnrolmentPage:
    """Form with the ₹9,999 batch chosen."""
    form.choose_course(course=data.PAID_COURSE, batch=data.PAID_BATCH)
    return form


# ---------------------------------------------------------------------------
# Opening, closing and the basic fields
# ---------------------------------------------------------------------------
class TestOpen:
    @pytest.mark.parametrize("student_id", data.STUDENT_IDS)
    def test_opens_for_each_student(self, add_enrolment, student_id):
        page = add_enrolment(student_id)
        assert page.active_tab() == "standard"
        assert page.options("course"), "No courses offered"

    def test_course_list_has_no_duplicates(self, form):
        courses = form.options("course")
        assert len(courses) == len(set(courses))

    def test_grade_narrows_the_courses(self, form):
        everything = form.options("course")
        form.select("grade", "Class 8")
        narrowed = form.wait_for_options("course")
        assert 0 < len(narrowed) < len(everything)

    def test_batch_waits_for_a_course(self, form):
        assert form.value("batch").lower().startswith("choose a course")

    def test_batches_show_end_date(self, form):
        form.select("course", data.PAID_COURSE)
        batches = form.wait_for_options("batch", "Fastrack")
        assert all("· ends" in b for b in batches), batches

    def test_closed_batch_is_not_offered(self, form):
        form.select("course", data.PAID_COURSE)
        batches = form.wait_for_options("batch", "Fastrack")
        assert not any(b.startswith(data.CLOSED_BATCH) for b in batches)

    def test_review_needs_a_batch(self, form):
        assert not form.review_enabled()

    def test_cancel_closes_and_changes_nothing(self, form, open_student):
        before = [s.name for s in open_student(data.MAIN_STUDENT).premium()]
        page = AddEnrolmentPage(form.page, form.timeout, form.base_url).open_dialog()
        page.choose_course(course=data.PAID_COURSE, batch=data.PAID_BATCH)
        page.cancel()
        assert [s.name for s in open_student(data.MAIN_STUDENT).premium()] == before

# ---------------------------------------------------------------------------
# Fee and full payment
# ---------------------------------------------------------------------------
class TestFullPayment:
    def test_fee_comes_from_batch_and_is_read_only(self, paid_form):
        assert rupees(paid_form.value("fee")) == data.PAID_FEE
        assert paid_form.is_read_only("fee")

    def test_full_payment_pays_everything(self, paid_form):
        assert paid_form.value("payment_type") == "Full payment"
        assert rupees(paid_form.value("first_payment")) == data.PAID_FEE
        assert rupees(paid_form.value("balance")) == 0

    def test_payment_types(self, paid_form):
        assert paid_form.options("payment_type") == data.PAYMENT_TYPES

    def test_review_summary(self, paid_form):
        paid_form.review()
        s = paid_form.review_summary()
        assert f"EPS{data.MAIN_STUDENT}" in s["Student"]
        if data.MAIN_STUDENT_NAME:  # real name kept out of the repository
            assert data.MAIN_STUDENT_NAME in s["Student"]
        assert s["Course"] == data.PAID_COURSE
        assert s["Batch"].startswith(data.PAID_BATCH)
        assert rupees(s["Payable"]) == data.PAID_FEE

    def test_back_keeps_the_choices(self, paid_form):
        paid_form.review()
        paid_form.back()
        assert paid_form.value("course") == data.PAID_COURSE
        assert paid_form.value("batch").startswith(data.PAID_BATCH)


# ---------------------------------------------------------------------------
# Discount
# ---------------------------------------------------------------------------
class TestDiscount:
    def test_negative_discount(self, paid_form):
        paid_form.set_discount(-5)
        assert "Enter a discount amount of ₹0 or more." in paid_form.try_review()

    def test_discount_more_than_fee(self, paid_form):
        paid_form.set_discount(data.PAID_FEE + 1)
        assert "Discount can't be more than the course fee." in paid_form.try_review()

    def test_discount_needs_a_reason(self, paid_form):
        paid_form.set_discount(500)
        assert paid_form.has_discount_reason()
        assert "Add a reason for the discount." in paid_form.try_review()

    def test_discount_lowers_payable(self, paid_form):
        paid_form.set_discount(500)
        paid_form.set_discount_reason("Automated test")
        assert rupees(paid_form.value("first_payment")) == data.PAID_FEE - 500
        assert paid_form.try_review() == []
        assert rupees(paid_form.review_summary()["Payable"]) == data.PAID_FEE - 500

# ---------------------------------------------------------------------------
# EMI
# ---------------------------------------------------------------------------
class TestEMI:
    @pytest.fixture(autouse=True)
    def _emi(self, paid_form):
        paid_form.set_payment_type("EMI")
        self.form = paid_form

    def test_options(self):
        assert self.form.options("instalments") == data.INSTALMENT_OPTIONS
        assert self.form.options("gap") == data.GAP_OPTIONS

    def test_instalments_required(self):
        assert "Choose the number of instalments." in self.form.try_review()

    def test_instalment_amount(self):
        self.form.type_into("first_payment", "3000")
        self.form.set_instalments(3)
        assert rupees(self.form.value("instalment_amount")) == (data.PAID_FEE - 3000) // 3

    @pytest.mark.parametrize("count", [2, 3, 4, 5])
    def test_schedule_adds_up(self, count):
        self.form.type_into("first_payment", "3000")
        self.form.set_instalments(count, 1)
        assert self.form.try_review() == []
        schedule = self.form.review_schedule()
        assert len(schedule) == count + 1
        assert sum(a for _, _, a in schedule) == data.PAID_FEE

    def test_bug_form_first_payment_and_balance_add_up(self):
        """ADE-1: when the balance doesn't split evenly, the form shows the typed first
        payment and a balance ₹1 short (₹3,000 + ₹4,998 on ₹7,999); Review then
        silently changes the first payment to ₹3,001."""
        count = 3
        first = 3000 + (0 if (data.PAID_FEE - 3000) % count else 1)  # leave a remainder
        self.form.type_into("first_payment", str(first))
        self.form.set_instalments(count)
        form_first = rupees(self.form.value("first_payment"))
        form_balance = rupees(self.form.value("balance"))
        assert self.form.try_review() == []
        review_first = rupees(self.form.review_summary()["First payment"])
        assert (form_first + form_balance, form_first) == (data.PAID_FEE, review_first)

    def test_last_instalment_after_batch_end(self):
        self.form.type_into("first_payment", "3000")
        self.form.set_instalments(5, 3)
        assert any("after the batch ends" in e for e in self.form.try_review())

    @pytest.mark.parametrize("first", [str(data.PAID_FEE), str(data.PAID_FEE + 1)])
    def test_first_payment_must_leave_something_for_emi(self, first):
        self.form.type_into("first_payment", first)
        self.form.set_instalments(2)
        assert "The first payment must be less than the amount payable." in self.form.try_review()


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------
class TestOtherRules:
    def test_tags(self, paid_form):
        assert paid_form.options("tag") == data.TAGS
        assert paid_form.value("tag") == data.TAGS[0]

# ---------------------------------------------------------------------------
# Monthly subscription
# ---------------------------------------------------------------------------
class TestMonthly:
    @pytest.mark.skip(reason="Add Enrolment has no Monthly subscription tab since Nov 2026 (develop)")
    def test_plan_shown_after_choosing_batch(self, form):
        form.switch_to("monthly")
        form.choose_course(grade=data.MONTHLY_GRADE, course=data.MONTHLY_COURSE)
        assert re.match(r"₹[\d,]+ a month", form.monthly_plan_text()), form.monthly_plan_text()


# ---------------------------------------------------------------------------
# Creating an enrolment. CHANGES DATA: opt-in only.
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not (data.RUN_MUTATING_TESTS and data.CREATE_STUDENT_ID),
                    reason="Creates an enrolment: set RUN_MUTATING_TESTS=true and ENROL_CREATE_STUDENT_ID")
class TestCreateEnrolment:
    def test_create_pending_enrolment(self, add_enrolment, open_student):
        page = add_enrolment(data.CREATE_STUDENT_ID)
        page.choose_course(course=data.PAID_COURSE, batch=data.PAID_BATCH)
        page.review()
        message = page.confirm()
        assert "Enrolment added" in message, message
        subs = [s for s in open_student(data.CREATE_STUDENT_ID).premium() if s.name == data.PAID_BATCH]
        assert subs, "New enrolment is not on the profile"
        new = subs[0]
        assert new.status == "Pending"
        assert new.amount("Course fee") == data.PAID_FEE and new.amount("Due") == data.PAID_FEE
