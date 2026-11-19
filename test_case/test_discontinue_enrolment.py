"""Tests for discontinuing an enrolment and the Discontinued list.

Two kinds of tests:

* Read-only (default). They open the Discontinue dialog, read it, pick values
  and close it with X or Escape. Submit is never pressed.
* TestDiscontinueSubmit really discontinues an enrolment. It runs only with
  RUN_MUTATING_TESTS=true and a throwaway student with two Active enrolments
  (see test_data/discontinue_data.py). It can't easily be undone.

Rules checked:
* After discontinuing, that enrolment's status is Discontinued and it is in
  Enrolments > Discontinued.
* If the student has another Active enrolment, that one stays Active, the
  student stays in the Students list with that course, and only the
  discontinued enrolment is in the Discontinued list.

Tests that check a known bug are normal tests: they FAIL until it is fixed.

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_discontinue_enrolment.py -v
"""

from __future__ import annotations

import time
from datetime import datetime

import pytest

from page.discontinue_enrolment_page import DiscontinuedListPage, DiscontinueEnrolmentPage as Dialog
from test_data import discontinue_data as data


@pytest.fixture
def dialog(discontinue_dialog) -> Dialog:
    """Dialog for a student with one Active enrolment and ₹0 paid."""
    return discontinue_dialog(data.ACTIVE_ONLY_STUDENT_ID)


@pytest.fixture
def mixed_dialog(discontinue_dialog) -> Dialog:
    """Dialog for a student with one Active and one Discontinued enrolment."""
    return discontinue_dialog(data.MIXED_STUDENT_ID)


# ---------------------------------------------------------------------------
# The dialog (never submitted)
# ---------------------------------------------------------------------------
class TestDialog:
    def test_title_matches_the_action(self, dialog):
        assert dialog.title() == "Discontinue An Enrolment", (
            f"The button says 'Discontinue An Enrolment' but the dialog is titled {dialog.title()!r}. "
            "It discontinues one enrolment, not the student.")

    def test_fields(self, dialog):
        labels = [lab.replace("*", "").strip() for lab in dialog.labels()]
        assert labels == ["Batch", "Reason", "Amount Received", "Discontinue with refund", "Remark"]

    def test_required_fields(self, dialog):
        assert dialog.is_required(Dialog.BATCH)
        assert dialog.is_required(Dialog.REASON)
        assert dialog.is_required(Dialog.REMARK)

    def test_required_fields_are_marked(self, dialog):
        marked = [lab for lab in dialog.labels() if "*" in lab]
        assert len(marked) >= 3, (
            f"Batch, Reason and Remark are required but not marked with * (labels: {dialog.labels()}). "
            "Add Exam Registration marks its required fields.")

    def test_reason_list(self, dialog):
        assert dialog.reason_options() == data.REASONS
        assert dialog.reason_label() == Dialog.REASON_PLACEHOLDER

    def test_amount_received_is_read_only(self, dialog):
        assert dialog.amount_is_read_only()

    def test_refund_disabled_when_nothing_was_paid(self, dialog):
        assert dialog.amount_received() in ("0", "0.00")
        assert not dialog.refund_enabled(), "Can't refund when nothing was received"

    def test_submit_disabled_until_reason_chosen(self, dialog):
        assert not dialog.submit_enabled()

    def test_submit_needs_remark_too(self, dialog):
        dialog.choose_reason("Others")
        assert not dialog.submit_enabled(), (
            "Submit is enabled with an empty Remark, although Remark is required. "
            "Only the browser's own check stops it.")

    def test_complimentary_course_note(self, dialog):
        assert data.COMPLIMENTARY_NOTE in dialog.dialog_text()

    def test_has_cancel_button(self, dialog):
        assert dialog.has_cancel_button(), "Only an X closes the dialog; other v3 dialogs have Cancel"

    @pytest.mark.parametrize("how", ["close_with_x", "close_with_escape"])
    def test_closing_changes_nothing(self, dialog, how):
        dialog.choose_reason("Others")
        dialog.type_remark("Automated test - not submitted")
        getattr(dialog, how)()
        assert not dialog.is_open()
        assert "Active" in dialog.loc("main table tbody tr").first.inner_text()

    def test_reopening_starts_fresh(self, dialog):
        dialog.choose_reason("Others")
        dialog.type_remark("Automated test - not submitted")
        dialog.close_with_escape()
        dialog.open_dialog()
        assert dialog.reason_label() == Dialog.REASON_PLACEHOLDER
        assert dialog.loc(Dialog.REMARK).first.input_value() == ""


# ---------------------------------------------------------------------------
# Student with one Active and one Discontinued enrolment (never submitted)
# ---------------------------------------------------------------------------
class TestBatchChoices:
    def test_only_active_enrolments_can_be_chosen(self, mixed_dialog):
        options = mixed_dialog.batch_options()
        assert data.MIXED_ACTIVE_BATCH in options
        assert data.MIXED_DISCONTINUED_BATCH not in options, (
            f"The Batch list offers {data.MIXED_DISCONTINUED_BATCH!r}, which is already Discontinued.")

    def test_first_active_batch_is_preselected(self, mixed_dialog):
        assert mixed_dialog.batch_label() == data.MIXED_ACTIVE_BATCH

    def test_amount_received_matches_paid(self, mixed_dialog):
        assert mixed_dialog.amount_received() == data.MIXED_ACTIVE_PAID

    def test_refund_allowed_when_money_was_received(self, mixed_dialog):
        assert mixed_dialog.refund_enabled()


# ---------------------------------------------------------------------------
# Lists: Discontinued and Students
# ---------------------------------------------------------------------------
class TestLists:
    def test_discontinued_list_columns(self, discontinued_list):
        assert discontinued_list.column_headers() == DiscontinuedListPage.EXPECTED_COLUMNS
        assert discontinued_list.total() > 0

    def test_discontinued_enrolment_is_listed(self, discontinued_list):
        rows = discontinued_list.search(data.MIXED_STUDENT_NAME).rows_for(data.MIXED_STUDENT_ID)
        batches = [r["BATCH"] for r in rows]
        assert data.MIXED_DISCONTINUED_BATCH in batches

    def test_active_enrolment_is_not_in_discontinued_list(self, discontinued_list):
        rows = discontinued_list.search(data.MIXED_STUDENT_NAME).rows_for(data.MIXED_STUDENT_ID)
        assert data.MIXED_ACTIVE_BATCH not in [r["BATCH"] for r in rows], "The Active enrolment is in the Discontinued list"

    def test_student_with_an_active_enrolment_stays_in_students_list(self, students_list):
        rows = students_list.search(f"EPS{data.MIXED_STUDENT_ID}").rows()
        assert [r.eps_id for r in rows] == [f"EPS{data.MIXED_STUDENT_ID}"]
        assert rows[0].primary_course == data.MIXED_ACTIVE_COURSE, (
            f"Primary course is {rows[0].primary_course!r}; it should be the Active course")

    def test_joined_column_is_the_students_join_date(self, open_student, discontinued_list):
        joined = open_student(data.MIXED_STUDENT_ID).joined_at()
        page = discontinued_list.open().wait_until_loaded().search(data.MIXED_STUDENT_NAME)
        row = page.rows_for(data.MIXED_STUDENT_ID)[0]
        shown = DiscontinuedListPage.joined_at(row)
        assert shown == joined, (
            f"JOINED shows {row['JOINED']} but the student joined {joined:%d %b %Y, %I:%M %p}. "
            "The column shows the enrolment date; rename it or show the join date.")

    def test_fee_is_not_less_than_a_sensible_minimum(self, discontinued_list):
        """A ₹9 fee with ₹3,001 paid was found in the list."""
        odd = [(r["NAME"], r["BATCH"], r["FEE"], r["PAID"]) for r in discontinued_list.rows()
               if int(r["FEE"].replace("₹", "").replace(",", "") or 0) < 100]
        assert not odd, f"Enrolments with a fee under ₹100: {odd}"


# ---------------------------------------------------------------------------
# Really discontinuing. CHANGES DATA: opt-in only.
# ---------------------------------------------------------------------------
submits = pytest.mark.skipif(
    not (data.RUN_MUTATING_TESTS and data.SUBMIT_STUDENT_ID and data.SUBMIT_BATCH and data.SUBMIT_KEEP_BATCH),
    reason="Discontinues an enrolment: set RUN_MUTATING_TESTS=true, DISCONTINUE_SUBMIT_STUDENT_ID, "
           "DISCONTINUE_SUBMIT_BATCH and DISCONTINUE_SUBMIT_KEEP_BATCH",
)

_done: dict[str, str] = {}


def _status(page, batch: str) -> str:
    for s in page.premium():
        if s.name.replace(" ", "") == batch.replace(" ", ""):
            return s.status
    return ""


@submits
class TestDiscontinueSubmit:
    def test_discontinue(self, discontinue_dialog, open_student):
        page = open_student(data.SUBMIT_STUDENT_ID)
        assert _status(page, data.SUBMIT_BATCH) == "Active", "Test data: the batch to discontinue must be Active"
        assert _status(page, data.SUBMIT_KEEP_BATCH) == "Active", "Test data: the other batch must be Active"
        dialog = discontinue_dialog(data.SUBMIT_STUDENT_ID)
        result = dialog.submit(data.SUBMIT_BATCH, data.SUBMIT_REASON, f"Automated test {time.strftime('%Y-%m-%d %H:%M')}")
        assert result["closed"], f"Submit did not go through. Errors: {result['errors']}"
        _done["at"] = datetime.now().isoformat()

    def test_status_is_discontinued(self, open_student):
        if not _done:
            pytest.skip("Nothing was discontinued")
        page = open_student(data.SUBMIT_STUDENT_ID)
        assert _status(page, data.SUBMIT_BATCH) == "Discontinued"

    def test_other_enrolment_stays_active(self, open_student):
        if not _done:
            pytest.skip("Nothing was discontinued")
        page = open_student(data.SUBMIT_STUDENT_ID)
        assert _status(page, data.SUBMIT_KEEP_BATCH) == "Active"

    def test_shows_in_discontinued_list(self, open_student, discontinued_list):
        if not _done:
            pytest.skip("Nothing was discontinued")
        name = open_student(data.SUBMIT_STUDENT_ID).name()
        rows = discontinued_list.open().wait_until_loaded().search(name).rows_for(data.SUBMIT_STUDENT_ID)
        batches = [r["BATCH"] for r in rows]
        assert data.SUBMIT_BATCH in batches, f"Discontinued list for this student: {batches}"
        assert data.SUBMIT_KEEP_BATCH not in batches, "The still-Active enrolment is in the Discontinued list"

    def test_student_stays_in_students_list(self, students_list):
        if not _done:
            pytest.skip("Nothing was discontinued")
        rows = students_list.search(f"EPS{data.SUBMIT_STUDENT_ID}").rows()
        assert [r.eps_id for r in rows] == [f"EPS{data.SUBMIT_STUDENT_ID}"]

    def test_discontinued_batch_no_longer_offered(self, discontinue_dialog):
        if not _done:
            pytest.skip("Nothing was discontinued")
        dialog = discontinue_dialog(data.SUBMIT_STUDENT_ID)
        assert data.SUBMIT_BATCH not in dialog.batch_options()
        assert data.SUBMIT_KEEP_BATCH in dialog.batch_options()
