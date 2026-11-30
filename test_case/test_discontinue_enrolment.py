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
        before = dialog.loc("main table tbody tr").first.inner_text()
        dialog.choose_reason("Others")
        dialog.type_remark("Automated test - not submitted")
        getattr(dialog, how)()
        assert not dialog.is_open()
        assert dialog.loc("main table tbody tr").first.inner_text() == before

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


# ---------------------------------------------------------------------------
# Which enrolments can be discontinued (read-only; checked 26 Nov 2026 on
# EPS397925, which has Active, Expired and trial subscriptions).
# ---------------------------------------------------------------------------
@pytest.fixture
def cases_dialog(discontinue_dialog) -> Dialog:
    return discontinue_dialog(data.CASES_STUDENT_ID)


class TestDialogChoices:
    def test_offers_active_and_expired_but_not_discontinued(self, cases_dialog, open_student):
        # open_student would reopen the page; read statuses from the dialog's student first.
        offered = set(cases_dialog.batch_options())
        cases_dialog.close_with_escape()
        statuses = {s.name.strip(): s.status for s in open_student(data.CASES_STUDENT_ID).premium()}
        discontinued = {name for name, status in statuses.items() if status == "Discontinued"}
        assert not offered & discontinued, f"Discontinued enrolments still offered: {offered & discontinued}"
        assert {name for name, status in statuses.items() if status == "Active"} <= offered



# ---------------------------------------------------------------------------
# The three discontinue cases. CHANGES DATA: opt-in. Each batch is
# discontinued once (set the batch names on CASES_STUDENT_ID).
#
#   BUG-DIS-3  Discontinuing an Expired enrolment moves its expiry forward to
#              today (Demo Batch_EPS_Class 9: 22 Oct 2026 -> 26 Nov 2026).
# ---------------------------------------------------------------------------
cases = pytest.mark.skipif(
    not (data.RUN_MUTATING_TESTS and (data.CASE_ACTIVE_BATCH or data.CASE_EXPIRED_BATCH or data.CASE_PAID_BATCH)),
    reason="Discontinues enrolments: set RUN_MUTATING_TESTS=true and DISCONTINUE_CASE_*_BATCH",
)


def _sub(open_student, batch):
    for s in open_student(data.CASES_STUDENT_ID).premium():
        if s.name.strip() == batch.strip():
            return s
    return None


@pytest.mark.mutating
@cases
class TestDiscontinueCases:
    def _discontinue(self, discontinue_dialog, batch, refund=False, reason="Student not interested in attending class"):
        page = discontinue_dialog(data.CASES_STUDENT_ID)
        result = page.submit(batch, reason, f"QA automated test: {batch}", refund=refund)
        assert result["closed"], result
        assert "Enrolment discontinued." in result["toasts"], result
        return result

    def test_active_without_refund(self, discontinue_dialog, open_student, discontinued_list):
        if not data.CASES_PHONE:
            pytest.skip("Set DISCONTINUE_CASES_PHONE (see test_data/private.py)")
        if not data.CASE_ACTIVE_BATCH:
            pytest.skip("Set DISCONTINUE_CASE_ACTIVE_BATCH")
        assert _sub(open_student, data.CASE_ACTIVE_BATCH).status == "Active"
        self._discontinue(discontinue_dialog, data.CASE_ACTIVE_BATCH)
        assert _sub(open_student, data.CASE_ACTIVE_BATCH).status == "Discontinued"
        discontinued_list.open(q=data.CASES_PHONE).wait_until_loaded()
        assert data.CASE_ACTIVE_BATCH in [r["BATCH"] for r in discontinued_list.rows()]

    def test_bug_expired_keeps_its_expiry(self, discontinue_dialog, open_student, discontinued_list):
        if not data.CASES_PHONE:
            pytest.skip("Set DISCONTINUE_CASES_PHONE (see test_data/private.py)")
        if not data.CASE_EXPIRED_BATCH:
            pytest.skip("Set DISCONTINUE_CASE_EXPIRED_BATCH")
        before = _sub(open_student, data.CASE_EXPIRED_BATCH)
        assert before.status == "Expired"
        self._discontinue(discontinue_dialog, data.CASE_EXPIRED_BATCH)
        after = _sub(open_student, data.CASE_EXPIRED_BATCH)
        assert after.status == "Discontinued"
        discontinued_list.open(q=data.CASES_PHONE).wait_until_loaded()
        assert data.CASE_EXPIRED_BATCH in [r["BATCH"] for r in discontinued_list.rows()]
        assert after.expiry == before.expiry, (
            f"BUG-DIS-3: discontinuing the Expired {data.CASE_EXPIRED_BATCH!r} moved its expiry from "
            f"{before.expiry} to {after.expiry}"
        )

    def test_paid_with_refund(self, discontinue_dialog, open_student, discontinued_list, refund_list):
        if not data.CASES_PHONE:
            pytest.skip("Set DISCONTINUE_CASES_PHONE (see test_data/private.py)")
        if not data.CASE_PAID_BATCH:
            pytest.skip("Set DISCONTINUE_CASE_PAID_BATCH (an Active batch with money received)")
        dialog = discontinue_dialog(data.CASES_STUDENT_ID)
        dialog.choose_batch(data.CASE_PAID_BATCH)
        assert float(dialog.amount_received() or 0) > 0 and dialog.refund_enabled()
        dialog.close_with_escape()
        self._discontinue(discontinue_dialog, data.CASE_PAID_BATCH, refund=True, reason="Financial Difficulty")
        discontinued_list.open(q=data.CASES_PHONE).wait_until_loaded()
        assert data.CASE_PAID_BATCH in [r["BATCH"] for r in discontinued_list.rows()]
        refund_list.type_search(f"EPS{data.CASES_STUDENT_ID}")
        assert refund_list.rows(), "No refund request was created"
